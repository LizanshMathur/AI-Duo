"""SQLite metadata and checksum-verified immutable source trees."""
import hashlib
import io
import os
import shutil
import sqlite3
import stat
import threading
import zipfile
from contextlib import contextmanager
from pathlib import Path

from .core import FILES, FILE_LIMIT, Problem, encode, file_list, identifier, new_id, now, strict_json


SCHEMA = """
CREATE TABLE projects(
    id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    head_revision_id TEXT, requirements TEXT NOT NULL DEFAULT ''
);
CREATE TABLE revisions(
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects ON DELETE CASCADE,
    parent_id TEXT REFERENCES revisions, created_at TEXT NOT NULL, origin TEXT NOT NULL,
    manifest TEXT NOT NULL, summary TEXT NOT NULL, validation TEXT NOT NULL, job_id TEXT,
    requirements TEXT NOT NULL DEFAULT ''
);
CREATE TABLE jobs(
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects ON DELETE CASCADE,
    base_revision TEXT, kind TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL, request TEXT NOT NULL, error TEXT, validation TEXT,
    revision_id TEXT, candidate TEXT
);
CREATE TABLE events(
    job_id TEXT NOT NULL REFERENCES jobs ON DELETE CASCADE, seq INTEGER NOT NULL,
    timestamp TEXT NOT NULL, phase TEXT NOT NULL, message TEXT NOT NULL, metrics TEXT NOT NULL,
    PRIMARY KEY(job_id, seq)
);
CREATE TABLE preferences(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE skills(
    id TEXT NOT NULL, version TEXT NOT NULL, checksum TEXT NOT NULL, markdown TEXT NOT NULL,
    source TEXT NOT NULL, enabled INTEGER NOT NULL, installed_at TEXT NOT NULL, PRIMARY KEY(id,version)
);
CREATE TABLE diagnostics(id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, code TEXT NOT NULL);
CREATE INDEX revision_history ON revisions(project_id, created_at DESC);
CREATE INDEX project_jobs ON jobs(project_id, created_at DESC);
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sync_dir(path):
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class Store:
    def __init__(self, root):
        self.root = Path(root).absolute()
        if self.root == self.root.parent:
            raise Problem("unsafe_storage", "Choose a private directory for AI Duo data.")
        self.lock = threading.RLock()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.safe(self.root)
        if os.name != "nt" and self.root.stat().st_mode & 0o077:
            raise Problem("private_storage", "Use a data directory accessible only to your user.")
        lock_path = self.safe(self.root / "workspace.lock")
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        self.lockfile = os.fdopen(fd, "r+b")
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lockfile.close()
            raise Problem("workspace_busy", "This data directory is already open.", 409) from None
        try:
            self.initialize()
        except BaseException:
            self.close()
            raise

    def initialize(self):
        self.dbpath = self.safe(self.root / "aiduo.sqlite3")
        self.directory(self.root / "projects")
        self.directory(self.root / "recovered")
        self.directory(self.root / "deleted")
        with self.db() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nPRAGMA user_version=2; COMMIT;")
            elif version == 1:
                db.executescript("BEGIN IMMEDIATE; ALTER TABLE revisions ADD COLUMN requirements "
                                 "TEXT NOT NULL DEFAULT ''; PRAGMA user_version=2; COMMIT;")
            elif version != 2:
                raise Problem("schema_version", "Open this data with its matching version of AI Duo.")
            db.execute("PRAGMA journal_mode=WAL")
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise Problem("database_corrupt", "Database integrity check failed. Restore a trusted backup.")
        self.recover()

    def close(self):
        self.lockfile.close()

    def safe(self, path):
        try:
            relative = path.relative_to(self.root)
        except ValueError:
            raise Problem("unsafe_storage", "A storage path escaped the workspace.", 409) from None
        current = self.root
        for part in ("", *relative.parts):
            if part == "..":
                raise Problem("unsafe_storage", "A storage path escaped the workspace.", 409)
            current = current / part
            try:
                info = current.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(info.st_mode) or (
                getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
            ):
                raise Problem("unsafe_storage", "A workspace path is a link. Restore trusted data.", 409)
        return path

    def directory(self, path):
        self.safe(path).mkdir(mode=0o700, parents=True, exist_ok=True)
        return path

    @contextmanager
    def db(self, write=False):
        for suffix in ("", "-wal", "-shm", "-journal"):
            self.safe(Path(str(self.dbpath) + suffix))
        with self.lock:
            db = sqlite3.connect(self.dbpath, timeout=5)
            db.row_factory = sqlite3.Row
            try:
                db.execute("PRAGMA foreign_keys=ON")
                if write:
                    db.execute("BEGIN IMMEDIATE")
                with db:
                    yield db
            finally:
                db.close()

    def recover(self):
        with self.db(True) as db:
            active = db.execute("SELECT id FROM jobs WHERE status IN ('queued','running','cancelling')").fetchall()
            for job in active:
                error = Problem("interrupted", "AI Duo stopped during this run. Retry from the last saved revision.")
                db.execute("UPDATE jobs SET status='interrupted',error=?,updated_at=?,"
                           "request=json_remove(request,'$.candidate') WHERE id=?",
                           (encode(error.data()), now(), job["id"]))
                self.add_event(db, job["id"], "interrupted", str(error))
            self.prune(db)
            projects = {row["id"]: row["head_revision_id"] for row in db.execute("SELECT * FROM projects")}
            expected = {}
            for row in db.execute("SELECT project_id,id FROM revisions"):
                expected.setdefault(row["project_id"], set()).add(row["id"])
            for folder in (self.root / "deleted").iterdir():
                target = self.root / "projects" / folder.name
                if folder.name in projects and not target.exists():
                    self.safe(folder).replace(self.safe(target))
                elif folder.name not in projects:
                    shutil.rmtree(self.safe(folder))
                    recovered = self.safe(self.root / "recovered" / folder.name)
                    if recovered.is_dir():
                        shutil.rmtree(recovered)
            for folder in (self.root / "projects").iterdir():
                if folder.name not in projects:
                    self.safe(folder).replace(self.directory(self.root / "recovered" / "unassigned") / new_id())
                    continue
                revisions = folder / "revisions"
                if self.safe(revisions).is_dir():
                    for revision in revisions.iterdir():
                        if revision.name not in expected.get(folder.name, set()):
                            self.safe(revision).replace(self.directory(self.root / "recovered" / folder.name) / new_id())
                staging = self.safe(folder / "staging")
                if staging.is_dir():
                    for draft in staging.iterdir():
                        self.safe(draft).replace(self.directory(self.root / "recovered" / folder.name) / new_id())
            for project, head in projects.items():
                try:
                    if head:
                        self.read_revision(project, head, db)
                except (Problem, OSError):
                    db.execute("INSERT INTO diagnostics(timestamp,code) VALUES (?,?)", (now(), "damaged_head"))

    @staticmethod
    def prune(db):
        db.execute("UPDATE jobs SET candidate=NULL WHERE candidate IS NOT NULL AND updated_at < "
                   "strftime('%Y-%m-%dT%H:%M:%f+00:00','now','-7 days')")
        db.execute("UPDATE jobs SET candidate=NULL WHERE id IN (SELECT id FROM (SELECT id,"
                   "row_number() OVER(PARTITION BY project_id ORDER BY updated_at DESC,id DESC) AS rank "
                   "FROM jobs WHERE candidate IS NOT NULL) WHERE rank>3)")
        db.execute("DELETE FROM diagnostics WHERE id NOT IN (SELECT id FROM diagnostics ORDER BY id DESC LIMIT 200)")

    def project(self, db, project):
        row = db.execute("SELECT * FROM projects WHERE id=?", (identifier(project),)).fetchone()
        if not row:
            raise Problem("project_missing", "This project was not found.", 404)
        return dict(row)

    def create(self, title):
        project, timestamp = new_id(), now()
        with self.db(True) as db:
            db.execute("INSERT INTO projects(id,title,created_at,updated_at) VALUES (?,?,?,?)",
                       (project, title, timestamp, timestamp))
            return self.project(db, project)

    def delete(self, project, expected):
        folder = self.root / "projects" / identifier(project)
        trash = self.root / "deleted" / project
        with self.lock:
            moved = False
            try:
                with self.db(True) as db:
                    self.expect(db, project, expected)
                    if self.safe(folder).exists():
                        folder.replace(self.safe(trash))
                        moved = True
                        sync_dir(folder.parent)
                        sync_dir(trash.parent)
                    db.execute("DELETE FROM projects WHERE id=?", (project,))
                    db.execute("DELETE FROM preferences WHERE key='last_project' AND value=?", (encode(project),))
            except BaseException:
                if moved:
                    trash.replace(folder)
                raise
            try:
                if moved:
                    shutil.rmtree(self.safe(trash))
                recovered = self.safe(self.root / "recovered" / project)
                if recovered.is_dir():
                    shutil.rmtree(recovered)
            except OSError:
                self.log("delete_cleanup")

    def expect(self, db, project, expected):
        row = self.project(db, project)
        if row["head_revision_id"] != expected:
            raise Problem("stale_revision", "The saved revision changed. Reopen it or preserve your edits before retrying.", 409)
        return row

    @staticmethod
    def add_event(db, job, phase, message, metrics=None):
        db.execute("INSERT INTO events SELECT ?,coalesce(max(seq),0)+1,?,?,?,? FROM events WHERE job_id=?",
                   (job, now(), phase, message, encode(metrics or {}), job))

    def log(self, code):
        try:
            with self.db(True) as db:
                db.execute("INSERT INTO diagnostics(timestamp,code) VALUES (?,?)", (now(), code))
                self.prune(db)
        except (OSError, sqlite3.Error, Problem):
            pass

    def read_revision(self, project, revision, db=None):
        if db is None:
            with self.db() as db:
                return self.read_revision(project, revision, db)
        row = db.execute("SELECT * FROM revisions WHERE id=? AND project_id=?",
                         (identifier(revision), identifier(project))).fetchone()
        if not row:
            raise Problem("revision_missing", "This revision was not found.", 404)
        path = self.safe(self.root / "projects" / project / "revisions" / revision)
        entry = dict(row)
        try:
            manifest = strict_json(entry["manifest"])
            if set(manifest) != set(FILES) or {p.name for p in path.iterdir()} != set(FILES):
                raise ValueError
            files = {}
            for name in FILES:
                fd = os.open(self.safe(path / name), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                             | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
                with os.fdopen(fd, "rb") as file:
                    if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                        raise ValueError
                    data = file.read(FILE_LIMIT + 1)
                if len(data) > FILE_LIMIT or digest(data) != manifest[name]:
                    raise ValueError
                files[name] = data.decode("utf-8", errors="strict")
        except (OSError, ValueError, TypeError):
            raise Problem("snapshot_damaged", "Saved files failed their integrity check. Restore a trusted revision or backup.", 409) from None
        entry.update(manifest=manifest, files=file_list(files), validation=strict_json(entry["validation"]))
        return entry

    def commit(self, job, files, summary, validation, requirements, stop, old_files=None):
        project, revision = job["project_id"], new_id()
        parent = job["base_revision"]
        folder = self.root / "projects" / identifier(project)
        if old_files is not None:
            changes = [name for name in FILES if files[name] != old_files[name]]
            validation["changed_files"] = changes
            if len(changes) == len(FILES) and job["kind"] == "ai":
                validation["checks"].append({"status": "warn", "message": "All three files changed. Recheck existing interactions."})
        manifest = {}
        with self.lock:
            stop.check()
            self.directory(folder / "staging")
            self.directory(folder / "revisions")
            staging = self.safe(folder / "staging" / identifier(job["id"]))
            final = self.safe(folder / "revisions" / revision)
            staging.mkdir(mode=0o700)
            try:
                for name in FILES:
                    data = files[name].encode("utf-8")
                    with (staging / name).open("xb") as target:
                        target.write(data)
                        target.flush()
                        os.fsync(target.fileno())
                    manifest[name] = digest(data)
                sync_dir(staging)
                with self.db(True) as db:
                    stop.check()
                    self.expect(db, project, parent)
                    status = db.execute("SELECT status FROM jobs WHERE id=?", (job["id"],)).fetchone()[0]
                    if status != "running":
                        raise Problem("cancelled", "Run cancelled.")
                    staging.replace(final)
                    sync_dir(final.parent)
                    sync_dir(staging.parent)
                    timestamp = now()
                    db.execute("INSERT INTO revisions VALUES (?,?,?,?,?,?,?,?,?,?)",
                               (revision, project, parent, timestamp, job["kind"], encode(manifest), summary,
                                encode(validation), job["id"], requirements))
                    db.execute("UPDATE projects SET head_revision_id=?,requirements=?,updated_at=? WHERE id=?",
                               (revision, requirements, timestamp, project))
                    db.execute("UPDATE jobs SET status='succeeded',revision_id=?,validation=?,updated_at=?,"
                               "request=json_remove(request,'$.candidate') WHERE id=?",
                               (revision, encode(validation), timestamp, job["id"]))
                    self.add_event(db, job["id"], "succeeded", "Validated revision saved.")
            finally:
                if staging.exists():
                    shutil.rmtree(self.safe(staging))
        return revision

    def export(self, project, revision):
        entry = self.read_revision(project, revision)
        result = io.BytesIO()
        with zipfile.ZipFile(result, "w") as archive:
            for file in entry["files"]:
                info = zipfile.ZipInfo(file["path"])
                info.external_attr = 0o644 << 16
                archive.writestr(info, file["content"], compress_type=zipfile.ZIP_DEFLATED)
        return result.getvalue()
