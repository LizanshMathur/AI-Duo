"""Local Markdown catalog, explicit installation and immutable job provenance."""
import re

from .core import ROOT, Problem, fields, now, string
from .store import digest

SLUG = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")
META = {"id", "name", "version", "description", "tags", "author", "license"}


def manifest(markdown):
    string(markdown, 64 * 1024)
    normalized = markdown.replace("\r\n", "\n")
    if not normalized.startswith("---\n") or "\n---\n" not in normalized[4:]:
        raise Problem("skill_manifest", "Provide a Markdown skill with the documented front matter.")
    header, body = normalized[4:].split("\n---\n", 1)
    string(header, 8192)
    string(body, 64 * 1024)
    data = {}
    for line in header.splitlines():
        key, sep, value = line.partition(": ")
        if (not sep or key not in META or key in data or not value or value != value.strip()
                or any(c in value for c in "[]{}&*<>!|\t\\`") or any(ord(c) < 32 for c in value)
                or any(ord(c) == 127 for c in value) or len(value) > 240):
            raise Problem("skill_manifest", "Use unique, plain scalar manifest fields.")
        data[key] = value
    if (data.keys() != META or len(data["id"]) > 48 or len(data["version"]) > 24
            or not SLUG.fullmatch(data["id"]) or not VERSION.fullmatch(data["version"])
            or len(data["name"]) > 80):
        raise Problem("skill_manifest", "Check the skill ID, version and required manifest fields.")
    tags = [tag.strip() for tag in data["tags"].split(",")]
    if len(tags) > 12 or any(len(tag) > 32 or not SLUG.fullmatch(tag) for tag in tags):
        raise Problem("skill_manifest", "Use comma-separated slug tags.")
    return dict(data, tags=tags, markdown=markdown, body=body, checksum=digest(markdown.encode()),
                installed=False, enabled=False)


class Skills:
    def __init__(self, store):
        self.store = store
        self.bundled = {}
        for path in sorted((ROOT / "skills").glob("*/SKILL.md")):
            row = manifest(path.read_text(encoding="utf-8"))
            if row["id"] != path.parent.name:
                raise RuntimeError("Bundled skill ID mismatch")
            self.bundled[row["id"], row["version"]] = dict(row, source="bundled")
        with store.db(True) as db:
            if not db.execute("SELECT 1 FROM preferences WHERE key='skills_initialized'").fetchone():
                for skill in self.bundled.values():
                    if skill["id"] in {"website-builder", "code-review"}:
                        self.put(db, skill, "bundled")
                db.execute("INSERT INTO preferences VALUES ('skills_initialized','true')")

    @staticmethod
    def put(db, skill, source):
        db.execute("INSERT INTO skills VALUES (?,?,?,?,?,1,?) ON CONFLICT(id,version) DO UPDATE SET "
                   "enabled=1", (skill["id"], skill["version"], skill["checksum"], skill["markdown"], source, now()))

    def catalog(self):
        rows = self.bundled.copy()
        with self.store.db() as db:
            for raw in db.execute("SELECT * FROM skills"):
                raw = dict(raw)
                skill = manifest(raw["markdown"])
                if skill["checksum"] != raw["checksum"] or (skill["id"], skill["version"]) != (raw["id"], raw["version"]):
                    raise Problem("skill_damaged", "An installed skill failed its integrity check.", 409)
                rows[raw["id"], raw["version"]] = dict(skill, source=raw["source"], installed=True,
                                                        enabled=bool(raw["enabled"]))
        return sorted(rows.values(), key=lambda row: (row["name"], row["version"]))

    def get(self, skill_id, version):
        for item in self.catalog():
            if (item["id"], item["version"]) == (skill_id, version):
                return item
        raise Problem("skill_missing", "This skill was not found.", 404)

    def install(self, skill_id, version):
        row = self.bundled.get((string(skill_id, 48), string(version, 24)))
        if not row:
            raise Problem("skill_missing", "This bundled skill was not found.", 404)
        with self.store.db(True) as db:
            db.execute("INSERT OR REPLACE INTO skills VALUES (?,?,?,?,?,1,?)",
                       (skill_id, version, row["checksum"], row["markdown"], "bundled", now()))
        return self.get(skill_id, version)

    def import_text(self, markdown):
        row = manifest(markdown)
        if any(key[0] == row["id"] for key in self.bundled):
            raise Problem("skill_collision", "This ID belongs to a bundled skill.", 409)
        with self.store.db(True) as db:
            existing = db.execute("SELECT checksum FROM skills WHERE id=? AND version=?",
                                  (row["id"], row["version"])).fetchone()
            if existing and existing["checksum"] != row["checksum"]:
                raise Problem("skill_collision", "Use a new version for changed skill content.", 409)
            if not existing:
                if db.execute("SELECT count(*) FROM skills").fetchone()[0] >= 128:
                    raise Problem("skill_limit", "Remove an installed skill before importing another.", 409)
                self.put(db, row, "imported")
        return self.get(row["id"], row["version"])

    def change(self, skill_id, version, enabled=None):
        with self.store.db(True) as db:
            row = self.get(skill_id, version)
            if not row["installed"]:
                raise Problem("skill_missing", "Install this skill first.", 404)
            if enabled is None:
                if row["source"] != "imported":
                    raise Problem("skill_bundled", "Bundled skills can be disabled or reset.")
                db.execute("DELETE FROM skills WHERE id=? AND version=?", (skill_id, version))
            else:
                if type(enabled) is not bool:
                    raise Problem("invalid_choice", "Choose enabled or disabled.")
                db.execute("UPDATE skills SET enabled=? WHERE id=? AND version=?", (enabled, skill_id, version))

    def recommend(self, prompt, project_type):
        words = set(re.findall(r"[a-z]+", f"{prompt} {project_type}".lower()))
        ranked = []
        for row in self.catalog():
            if row["source"] == "imported" and not row["enabled"]:
                continue
            matches = sorted(words.intersection(row["tags"]))
            fallback = {"website-builder": 0, "code-review": 1, "responsive-design": 2}
            if matches or row["id"] in fallback:
                ranked.append((-len(matches), fallback.get(row["id"], 9), row["id"], row["version"],
                               dict(row, reason="Matches " + ", ".join(matches) if matches else "Useful for a static website")))
        return [item[-1] for item in sorted(ranked)[:3]]

    def select(self, items):
        if type(items) is not list or len(items) > 3:
            raise Problem("skill_selection", "Choose up to three installed skills.")
        selected = {}
        for item in items:
            fields(item, ("id", "version"))
            row = self.get(string(item["id"], 48), string(item["version"], 24))
            if not row["enabled"] or row["id"] in selected:
                raise Problem("skill_selection", "Enable the skill and choose only one version per ID.", 409)
            selected[row["id"]] = {k: row[k] for k in ("id", "version", "checksum", "source", "body")}
            selected[row["id"]]["body"] = row["body"][:1800]
        return list(selected.values())
