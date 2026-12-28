"""One local job at a time with durable events, cancellation and atomic commit."""
import sqlite3
import threading
import time
from collections import OrderedDict

from .browser import validate
from .core import MODE_LIMITS, Problem, Stop, encode, file_list, identifier, new_id, now, snapshot, strict_json
from .policy import static_checks
from .reasoning import SOURCE, UNSUPPORTED, context, parse

TERMINAL = {"succeeded", "failed", "cancelled", "interrupted"}
CANDIDATE_FAILURES = {"test_failed", "test_unavailable", "invalid_model_json", "model_context", "model_protocol"}


class Jobs:
    def __init__(self, store, ollama, close_previews, validation=validate):
        self.store = store
        self.ollama = ollama
        self.close_previews = close_previews
        self.validate = validation
        self.active = None
        self.unpersisted = OrderedDict()

    def submit(self, project, base, kind, request):
        with self.store.lock:
            if self.active:
                raise Problem("busy", "A run is already active. Stop it or wait for it to finish.", 409, True)
            job_id, timestamp = new_id(), now()
            with self.store.db(True) as db:
                self.store.expect(db, project, base)
                db.execute("INSERT INTO jobs(id,project_id,base_revision,kind,status,created_at,updated_at,request) "
                           "VALUES (?,?,?,?,'queued',?,?,?)",
                           (job_id, project, base, kind, timestamp, timestamp, encode(request)))
                self.store.add_event(db, job_id, "queued", "Run queued.")
            period = MODE_LIMITS[request["mode"]][1] if kind == "ai" else 55
            stop = Stop(period)
            worker = threading.Thread(target=self.run, args=(job_id, stop), daemon=True)
            self.active = (job_id, stop, worker)
            worker.start()
            return {"job_id": job_id}

    def read(self, job_id, private=False):
        with self.store.db() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (identifier(job_id),)).fetchone()
            if not row:
                raise Problem("job_missing", "This run was not found.", 404)
            job = dict(row)
        job.update(self.unpersisted.get(job_id, {}))
        for name in ("request", "validation", "error", "candidate"):
            if job[name] is not None:
                job[name] = strict_json(job[name])
        if not private:
            request = job["request"]
            job["request"] = {key: value for key, value in request.items()
                              if key in {"builder", "critic", "mode", "profile", "timeout", "keep_alive"}}
            if "skills" in request:
                job["request"]["skills"] = [{k: v for k, v in item.items() if k != "body"} for item in request["skills"]]
            job["candidate_available"] = job.pop("candidate") is not None
        return job

    def history(self, project):
        with self.store.db() as db:
            self.store.project(db, project)
            return [dict(row) for row in db.execute(
                "SELECT id,kind,status,base_revision,revision_id,created_at,updated_at FROM jobs "
                "WHERE project_id=? ORDER BY created_at DESC,rowid DESC LIMIT 100", (project,))]

    def events(self, job, after):
        with self.store.db() as db:
            if not db.execute("SELECT 1 FROM jobs WHERE id=?", (identifier(job),)).fetchone():
                raise Problem("job_missing", "This run was not found.", 404)
            return [dict(row, metrics=strict_json(row["metrics"])) for row in db.execute(
                "SELECT seq,timestamp,phase,message,metrics FROM events WHERE job_id=? AND seq>? ORDER BY seq LIMIT 100",
                (job, after))]

    def log(self, job, phase, message, metrics=None):
        with self.store.db(True) as db:
            self.store.add_event(db, job, phase, message, metrics)
            db.execute("UPDATE jobs SET updated_at=? WHERE id=?", (now(), job))

    def candidate(self, job_id):
        job = self.read(job_id, private=True)
        if job["candidate"] is None:
            raise Problem("candidate_missing", "This run has no retained draft.", 404)
        return job["candidate"]

    def discard(self, job_id):
        with self.store.db(True) as db:
            db.execute("UPDATE jobs SET candidate=NULL WHERE id=?", (identifier(job_id),))

    def retry(self, job_id, use_candidate=False):
        job = self.read(job_id, private=True)
        if job["status"] not in TERMINAL - {"succeeded"}:
            raise Problem("retry_unavailable", "Retry is available for a finished unsuccessful run.", 409)
        request = job["request"]
        if use_candidate:
            if job["kind"] != "ai" or job["candidate"] is None:
                raise Problem("candidate_missing", "This run has no retained AI draft.", 404)
            request["candidate"] = job["candidate"]
        else:
            request.pop("candidate", None)
        with self.store.db() as db:
            head = self.store.project(db, job["project_id"])["head_revision_id"]
        if job["kind"] != "ai" and head != job["base_revision"]:
            raise Problem("stale_revision", "The saved revision changed. Open the editor and review your changes.", 409)
        return self.submit(job["project_id"], head, job["kind"], request)

    def cancel(self, job):
        with self.store.lock:
            identifier(job)
            if not self.active or self.active[0] != job:
                raise Problem("run_finished", "This run is already finished.", 409)
            with self.store.db(True) as db:
                state = db.execute("SELECT status FROM jobs WHERE id=?", (job,)).fetchone()[0]
                if state in TERMINAL:
                    raise Problem("run_finished", "This run is already finished.", 409)
                if state != "cancelling":
                    db.execute("UPDATE jobs SET status='cancelling',updated_at=? WHERE id=?", (now(), job))
                    self.store.add_event(db, job, "cancelling", "Stopping the current operation.")
            self.active[1].cancel()

    def shutdown(self):
        with self.store.lock:
            current = self.active
            if current:
                try:
                    self.cancel(current[0])
                except Problem:
                    pass
        if current:
            current[2].join(timeout=35)

    def run(self, job_id, stop):
        validation = candidate = None
        try:
            with self.store.lock:
                stop.check()
                with self.store.db(True) as db:
                    db.execute("UPDATE jobs SET status='running',updated_at=? WHERE id=?", (now(), job_id))
                    self.store.add_event(db, job_id, "preparing", "Checking project and local prerequisites.")
                job = self.read(job_id, private=True)
                self.close_previews()
            project = job["project_id"]
            base = job["base_revision"]
            request = job["request"]
            with self.store.db() as db:
                requirements = self.store.expect(db, project, base)["requirements"]
                try:
                    previous = snapshot(self.store.read_revision(project, base, db)["files"]) if base else None
                except Problem as error:
                    if job["kind"] != "restore" or error.code not in {"snapshot_damaged", "unsafe_storage"}:
                        raise
                    previous = None

            def test(source):
                nonlocal validation, candidate
                stop.check()
                self.log(job_id, "validating", "Checking source policy and rendering in isolated Chromium.")
                candidate = source if not any(
                    item["status"] == "failed" for item in static_checks(source)) else candidate
                validation = self.validate(source, stop)
                self.log(job_id, "validated", f"Validation {validation['status']}.",
                         {"status": validation["status"], "viewports": len(validation["viewports"])})
                if validation["status"] == "unavailable":
                    raise Problem("test_unavailable", "Browser checks are unavailable. Check setup before retrying.", 503, True)
                return validation

            if job["kind"] == "ai":
                files, summary, requirements = self.generate(job_id, request, previous, requirements, test, stop)
            elif job["kind"] == "restore":
                version = self.store.read_revision(project, request["revision_id"])
                files, summary = snapshot(version["files"]), "Restored revision " + version["id"][:8]
                requirements = version["requirements"]
                test(files)
            else:
                files, summary = snapshot(request["files"]), "Saved manual edits"
                test(files)
            if validation["status"] != "passed":
                raise Problem("test_failed", "Required checks failed. Review the findings before retrying.", 422, True)
            self.log(job_id, "finalizing", "Saving an immutable revision.")
            self.store.commit(job, files, summary, validation, requirements, stop, previous)
        except Problem as error:
            self.finish(job_id, stop, error, validation, candidate)
        except (OSError, sqlite3.Error):
            self.finish(job_id, stop, Problem("storage_error", "Storage could not complete this run. Check space and permissions.", 503, True),
                        validation, candidate)
        except Exception:
            self.finish(job_id, stop, Problem("run_error", "The run stopped unexpectedly. Check diagnostics and retry.", 500, True),
                        validation, candidate)
        finally:
            with self.store.lock:
                self.active = None

    def finish(self, job, stop, error, report, candidate):
        with self.store.lock:
            if stop.event.is_set():
                error = Problem("cancelled", "Run cancelled. Your saved revision is intact.")
            status = "cancelled" if error.code == "cancelled" else "failed"
            if report is None:
                report = {"status": status, "checks": [], "viewports": []}
            elif status == "cancelled":
                report["status"] = status
            try:
                with self.store.db(True) as db:
                    db.execute("UPDATE jobs SET status=?,error=?,validation=?,candidate=?,updated_at=?,"
                               "request=json_remove(request,'$.candidate') WHERE id=?",
                               (status, encode(error.data()), encode(report),
                                encode(file_list(candidate)) if candidate and error.code in CANDIDATE_FAILURES else None, now(), job))
                    self.store.add_event(db, job, status, str(error))
                    self.store.prune(db)
            except (OSError, sqlite3.Error, Problem):
                self.unpersisted[job] = {"status": status, "updated_at": now(), "error": encode(error.data()),
                                         "validation": encode(report), "candidate": None}
                if len(self.unpersisted) > 16:
                    self.unpersisted.popitem(last=False)
                self.store.log("job_state_write")
            if status == "failed":
                self.store.log(error.code)

    def generate(self, job, request, previous, requirements, test, stop):
        if UNSUPPORTED.search(request["prompt"]):
            raise Problem("unsupported_scope", "AI Duo builds offline websites. Describe a version without accounts, payments, private file access, commands, or a backend.", 422)
        installed = self.ollama.models(stop)
        builder = self.ollama.local_model(request["builder"], installed, stop)
        critic = builder
        if request["mode"] != "Fast" and request["critic"] != builder["name"]:
            critic = self.ollama.local_model(request["critic"], installed, stop)
        self.log(job, "models", "Verified installed local model weights.", {
            "builder": builder["name"], "builder_digest": builder["digest"],
            "critic": critic["name"], "critic_digest": critic["digest"], "single_model": builder == critic,
        })
        mode = request["mode"]
        candidate = snapshot(request["candidate"]) if request.get("candidate") else previous
        call_count = 0
        repaired = False
        started = time.monotonic()

        def call(stage, model, source, feedback=None, retry_contract=False):
            nonlocal call_count, repaired
            stop.check()
            if call_count >= {"Fast": 2, "Balanced": 4, "Deep": 7}[mode]:
                raise Problem("call_budget", "This run reached its model call limit.", 422)
            messages, schema, options, selected = context(stage, request, requirements, source, feedback)
            call_count += 1
            label = stage + "_schema_retry" if retry_contract else stage
            self.log(job, label, f"{stage.capitalize()} with {model['name']}.",
                     {"call": call_count, "context": options["num_ctx"], "output_limit": options["num_predict"],
                      "skill_excerpts": selected})
            timeout = min(request["timeout"], max(0.1, stop.deadline - time.monotonic()))
            metrics = {}
            try:
                raw, metrics = self.ollama.chat(model, messages, schema, options, stop, timeout,
                                                 request["keep_alive"] if builder == critic else 0)
                result = parse(raw, schema)
            except Problem as error:
                if metrics:
                    self.log(job, stage + "_invalid", str(error), metrics)
                if error.code not in {"invalid_model_json", "model_context"} or repaired:
                    raise
                repaired = True
                if schema is SOURCE:
                    return call("repair", builder, source, {"contract": str(error), "findings": feedback})
                return call(stage, model, source, {"contract": "Your previous JSON did not match the schema. Keep it short.",
                                                    "findings": feedback}, retry_contract=True)
            metrics["elapsed_seconds"] = round(time.monotonic() - started, 2)
            if schema is SOURCE:
                self.log(job, stage + "_result", "Model returned the three source files.", metrics)
            elif stage == "critique":
                self.log(job, stage + "_result", result["summary"], metrics)
                for finding in result["findings"]:
                    self.log(job, "finding", f"{finding['severity']} · {finding['path']} · {finding['description']} · {finding['suggestion']}")
            elif stage == "verify":
                self.log(job, stage + "_result", result["summary"], metrics)
                for limitation in result["remaining_limitations"]:
                    self.log(job, "limitation", limitation)
            else:
                self.log(job, stage + "_result", "Model returned a plan and proposed checks.", metrics)
            return result

        def measured(report):
            return {"status": report["status"], "checks": report["checks"][:6]}

        plan = call("plan", builder, candidate) if mode == "Deep" else None
        current = call("build", builder, candidate, plan)
        report = test(current["files"])
        if mode != "Fast":
            review = call("critique", critic, current["files"], measured(report))
            current = call("revise", builder, current["files"],
                           {"tests": measured(report), "review": review["findings"][:4]})
            report = test(current["files"])
        if mode == "Deep":
            if report["status"] == "passed":
                self.log(job, "improve_skipped", "No required check failed. Kept the verified candidate.")
            else:
                current = call("improve", builder, current["files"], measured(report))
                report = test(current["files"])
        if report["status"] == "failed" and not repaired:
            repaired = True
            current = call("repair", builder, current["files"], measured(report))
            report = test(current["files"])
        if mode == "Deep" and report["status"] == "passed":
            call("verify", critic, None, measured(report))
        if report["status"] != "passed":
            raise Problem("test_failed", "Required checks failed after the bounded model passes. Review the findings.", 422, True)
        summary = current["summary"]
        updated = (requirements + "\n" if requirements else "") + request["prompt"][:600]
        return current["files"], summary, updated[-1300:]
