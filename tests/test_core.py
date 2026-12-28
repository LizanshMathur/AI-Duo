import io
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from aiduo.core import Problem, Stop, encode, file_list, local_address, new_id, now, snapshot, strict_json, trusted_origin
from aiduo.policy import static_checks
from aiduo.reasoning import SOURCE, context, parse
from aiduo.skills import Skills, manifest
from aiduo.store import SCHEMA, Store
from tests.fixture import SITE


class Contracts(unittest.TestCase):
    def test_strict_files(self):
        self.assertEqual(snapshot(file_list(SITE)), SITE)
        for path in ("../index.html", "%2e%2e/index.html", "C:\\index.html", "INDEX.HTML", "app.js", "index.html\0"):
            with self.subTest(path=path), self.assertRaises(Problem):
                snapshot([dict(path=path, content="test"), *file_list(SITE)[1:]])
        for bad in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'):
            with self.assertRaises(ValueError):
                strict_json(bad)
        for bad in ("{", "```json{}\n```", encode({"summary": "ok", "files": file_list(SITE), "extra": 1})):
            with self.assertRaises(Problem):
                parse(bad, SOURCE)

    def test_scope_checks(self):
        self.assertEqual(static_checks(SITE)[0]["status"], "passed")
        for snippet in ('<meta http-equiv="refresh" content="0">', '<img src="photo.png">',
                        '<div class">event" data-category="music">Music</div>',
                        '<iframe src="app.js"></iframe>', '<a href="https://example.invalid/">bad</a>',
                        '<button onclick="alert(1)">button</button>', '<script>invalid</script>'):
            with self.subTest(snippet=snippet):
                site = dict(SITE)
                site["index.html"] = site["index.html"].replace("</body>", snippet + "</body>")
                self.assertTrue(any(check["status"] == "failed" for check in static_checks(site)))
        self.assertEqual(static_checks(dict(SITE, **{"styles.css": '@import "resource.css"'}))[-1]["status"], "failed")

    def test_local_configuration(self):
        self.assertEqual(local_address("http://localhost:11434"), ("127.0.0.1", 11434))
        self.assertEqual(local_address("http://[::1]:11434"), ("::1", 11434))
        for url in ("https://localhost", "http://192.168.0.1", "http://user@localhost",
                    "http://localhost/", "http://localhost?", "http://localhost:0", "http://2130706433"):
            with self.subTest(url=url), self.assertRaises(Problem):
                local_address(url)
        for url in ("http://name.tail.ts.net", "https://name.tail.ts.net.evil.invalid", "https://name.tail.ts.net/"):
            with self.assertRaises(Problem):
                trusted_origin(url)

    def test_context_budget_preserves_files(self):
        request = {"prompt": "Update a heading", "skills": [{"id": "help", "body": "x" * 5000}],
                   "profile": 4096, "mode": "Balanced"}
        messages, schema, options, count = context("revise", request, "Keep toggle", SITE, None)
        data = strict_json(messages[1]["content"])
        self.assertEqual(data["project_files"], file_list(SITE))
        self.assertEqual(count, 1)
        self.assertIs(schema, SOURCE)
        self.assertLessEqual(options["num_predict"], 3072)
        with self.assertRaisesRegex(Problem, "exceed"):
            context("build", dict(request, prompt="x" * 20000), "", SITE, None)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(self.root)
        self.addCleanup(lambda: self.store.close())
        self.project = self.store.create("Workshop")["id"]
        self.report = {"status": "passed", "checks": [], "viewports": []}

    def job(self, base=None):
        job = {"id": new_id(), "project_id": self.project, "base_revision": base, "kind": "manual"}
        with self.store.db(True) as db:
            db.execute("INSERT INTO jobs(id,project_id,base_revision,kind,status,created_at,updated_at,request) "
                       "VALUES (?,?,?,?,'running',?,?,'{}')",
                       (job["id"], self.project, base, "manual", now(), now()))
        return job

    def test_schema_migration_keeps_existing_projects(self):
        self.store.close()
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "aiduo.sqlite3"
            with sqlite3.connect(database) as db:
                v1 = SCHEMA.replace("job_id TEXT,\n    requirements TEXT NOT NULL DEFAULT ''", "job_id TEXT")
                db.executescript(v1 + "\nPRAGMA user_version=1;")
                db.execute("INSERT INTO projects(id,title,created_at,updated_at) VALUES (?,?,?,?)",
                           (self.project, "Older project", now(), now()))
            migrated = Store(directory)
            try:
                with migrated.db() as db:
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                    self.assertEqual(migrated.project(db, self.project)["title"], "Older project")
            finally:
                migrated.close()
        self.store = Store(self.root)

    def test_commit_export_conflict_and_tamper(self):
        revision = self.store.commit(self.job(), SITE, "saved", self.report, "", Stop(10))
        export = self.store.export(self.project, revision)
        with zipfile.ZipFile(io.BytesIO(export)) as archive:
            self.assertEqual(archive.namelist(), list(SITE))
            self.assertEqual(archive.read("app.js").decode(), SITE["app.js"])
        self.assertEqual(export, self.store.export(self.project, revision))
        with self.assertRaisesRegex(Problem, "changed"):
            self.store.commit(self.job(), SITE, "stale", self.report, "", Stop(10))
        folder = self.root / "projects" / self.project / "revisions" / revision
        (folder / "unknown.txt").touch()
        with self.assertRaises(Problem):
            self.store.export(self.project, revision)
        (folder / "unknown.txt").unlink()
        target = folder / "styles.css"
        target.unlink()
        target.write_text("modified")
        with self.assertRaises(Problem):
            self.store.export(self.project, revision)

    def test_fsync_failure_cancel_and_restart(self):
        previous = self.store.commit(self.job(), SITE, "saved", self.report, "", Stop(10))
        interrupted = self.job(previous)
        with patch("aiduo.store.sync_dir", side_effect=OSError("disk unavailable")), self.assertRaises(OSError):
            self.store.commit(interrupted, SITE, "unwritten", self.report, "", Stop(10))
        stopped = Stop(10)
        stopped.cancel()
        with self.assertRaises(Problem):
            self.store.commit(self.job(previous), SITE, "stopped", self.report, "", stopped)
        with self.assertRaises(Problem):
            Store(self.root)
        self.store.close()
        self.store = Store(self.root)
        with self.store.db() as db:
            self.assertEqual(self.store.project(db, self.project)["head_revision_id"], previous)
            status = db.execute("SELECT status FROM jobs WHERE id=?", (interrupted["id"],)).fetchone()[0]
        self.assertEqual(status, "interrupted")
        self.assertEqual(snapshot(self.store.read_revision(self.project, previous)["files"]), SITE)

    def test_atomic_db_failure_leaves_recoverable_orphan(self):
        previous = self.store.commit(self.job(), SITE, "initial", self.report, "", Stop(10))
        failing = self.job(previous)
        with patch.object(self.store, "add_event", side_effect=sqlite3.OperationalError("disk full")), self.assertRaises(sqlite3.Error):
            self.store.commit(failing, SITE, "rolled back", self.report, "", Stop(10))
        self.store.close()
        self.store = Store(self.root)
        with self.store.db() as db:
            self.assertEqual(self.store.project(db, self.project)["head_revision_id"], previous)
        self.assertEqual(len(list((self.root / "recovered" / self.project).iterdir())), 1)

    def test_delete_keeps_other_projects(self):
        revision = self.store.commit(self.job(), SITE, "initial", self.report, "", Stop(10))
        other = self.store.create("Other")["id"]
        self.store.delete(self.project, revision)
        with self.store.db() as db:
            with self.assertRaises(Problem):
                self.store.project(db, self.project)
            self.assertEqual(self.store.project(db, other)["title"], "Other")

    def test_skills_provenance_and_version_collision(self):
        skills = Skills(self.store)
        shipped = skills.get("website-builder", "1.0.0")
        markdown = shipped["markdown"].replace("id: website-builder", "id: lab-skill") + "\nAdvisory fixture text."
        with self.assertRaises(Problem):
            manifest(markdown.replace("id: lab-skill", "id: ../lab"))
        with self.assertRaises(Problem):
            manifest(markdown.replace("tags: website", "tags: &alias website"))
        with self.assertRaises(Problem):
            manifest(markdown + "x" * 65536)
        with self.assertRaises(Problem):
            skills.import_text(shipped["markdown"])
        imported = skills.import_text(markdown)
        with self.assertRaises(Problem):
            skills.import_text(markdown + " changed")
        skills.import_text(markdown.replace("version: 1.0.0", "version: 1.0.1"))
        selected = skills.select([{"id": "lab-skill", "version": "1.0.0"}])
        self.assertEqual(selected[0]["checksum"], imported["checksum"])
        skills.change("lab-skill", "1.0.0", False)
        with self.assertRaises(Problem):
            skills.select([{"id": "lab-skill", "version": "1.0.0"}])
        skills.change("lab-skill", "1.0.0")
        self.assertEqual(skills.recommend("portfolio design", "")[0]["id"], "frontend-design")


if __name__ == "__main__":
    unittest.main()
