import http.client
import json
import socket
import time
import unittest
from unittest.mock import patch

from aiduo.core import BODY_LIMIT, Problem, Stop, file_list
from aiduo.ollama import Ollama
from aiduo.policy import static_checks
from tests.fixture import Client, NAME, SECOND, SITE, fixture, workspace_http


def deterministic_validation(files, stop):
    stop.check()
    checks = static_checks(files)
    return {"status": "failed" if any(item["status"] == "failed" for item in checks) else "passed",
            "checks": checks, "viewports": []}


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model_cm = fixture()
        cls.model, cls.url = cls.model_cm.__enter__()
        cls.addClassCleanup(cls.model_cm.__exit__, None, None, None)
        cls.workspace_cm = workspace_http(cls.url, private="https://host.team.ts.net")
        cls.workspace, cls.server = cls.workspace_cm.__enter__()
        cls.addClassCleanup(cls.workspace_cm.__exit__, None, None, None)
        cls.workspace.jobs.validate = deterministic_validation
        cls.client = Client(cls.server.server_port)
        cls.client.pair(cls.workspace.sessions.code)

    def project(self):
        return self.client.take("/projects", "POST", {"title": self._testMethodName})["id"]

    def run_job(self, project, **kwargs):
        job = self.client.run(project, **kwargs)
        return self.client.wait(job)

    def test_auth_headers_limits_and_private_origin(self):
        session = Client(self.server.server_port)
        self.assertEqual(session.call("/projects")[0], 401)
        self.assertEqual(self.client.call("/projects", extra={"Host": "unrelated.invalid"})[0], 403)
        self.assertEqual(self.client.call("/projects", "POST", {"title": "Denied"}, {"Origin": "https://unrelated.invalid"})[0], 403)
        self.assertEqual(self.client.call("/projects", "POST", {"title": "Denied"}, {"X-AIDuo-CSRF": "incorrect"})[0], 403)
        self.assertEqual(self.client.call("/projects", "POST", {"title": "Denied"}, {"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(session.call("/session/pair", "POST", {"code": "expired"})[0], 401)
        socket_connection = socket.create_connection(("127.0.0.1", self.server.server_port))
        token_cookie = self.client.cookies
        csrf = self.client.csrf
        with socket_connection:
            socket_connection.sendall((
                f"POST /api/v1/projects HTTP/1.1\r\nHost: 127.0.0.1:{self.server.server_port}\r\n"
                f"Origin: {self.server.origin}\r\nCookie: {token_cookie}\r\nX-AIDuo-CSRF: {csrf}\r\n"
                f"Content-Type: application/json\r\nContent-Length: {BODY_LIMIT+1}\r\n\r\n").encode())
            self.assertIn(b"413", socket_connection.recv(128))
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        with self.subTest("duplicate Host"):
            connection.putrequest("GET", "/health", skip_host=True)
            connection.putheader("Host", f"127.0.0.1:{self.server.server_port}")
            connection.putheader("Host", "unrelated.invalid")
            connection.endheaders()
            self.assertEqual(connection.getresponse().status, 400)
            connection.close()
        private = Client(self.server.server_port, "https://host.team.ts.net")
        # Rotate the local terminal code for the test, without sharing any session.
        self.workspace.sessions.code = "private-fixture-code"
        secure = private.pair(self.workspace.sessions.code)
        self.assertIn("__Host-aiduo=", secure)
        self.assertIn("; Secure", secure)
        self.assertIn("HttpOnly", secure)
        self.assertEqual(private.call("/settings", extra={"X-Forwarded-Host": "unrelated.invalid"})[0], 403)
        self.assertEqual(private.call("/settings", extra={"X-Forwarded-Proto": "http"})[0], 403)
        self.assertEqual(private.call("/settings", extra={"X-Forwarded-Proto": "https"})[0], 200)
        self.assertEqual(private.call("/session/logout", "POST")[0], 200)
        self.assertEqual(private.call("/settings")[0], 401)

    def test_modes_provenance_context_and_redaction(self):
        project = self.project()
        install = self.client.take("/skills/install", "POST", {"id":"frontend-design","version":"1.0.0"})
        chosen = [{"id": install["id"], "version": install["version"]}]
        base = None
        for mode, stages in (("Fast", ["build"]), ("Balanced", ["build", "critique", "revise"]),
                             ("Deep", ["plan", "build", "critique", "revise", "verify"])):
            start = len(self.model.calls)
            job = self.run_job(project, base=base, mode=mode, critic=NAME, skills=chosen)
            self.assertEqual(job["status"], "succeeded", job)
            self.assertEqual(job["request"]["skills"][0]["checksum"], install["checksum"])
            calls = self.model.calls[start:]
            self.assertEqual([call[0] for call in calls], stages)
            self.assertTrue(all(call[1]["keep_alive"] == 0 and call[1].get("think") is False for call in calls))
            self.assertIn("advisory_skills", calls[0][2])
            self.assertNotIn("private fixture trace", json.dumps(self.client.take("/jobs/" + job["id"] + "/events")))
            if base:
                self.assertEqual(calls[0][2]["project_files"], file_list(SITE))
            base = job["revision_id"]

    def test_repair_caps_and_bad_transports_preserve_head(self):
        project = self.project()
        original = self.run_job(project)["revision_id"]
        for prompt, code in (("fixture:malformed", "invalid_model_json"), ("fixture:truncated", "model_protocol"),
                             ("fixture:oversize", "model_protocol"), ("fixture:escaping", "invalid_model_json"),
                             ("fixture:unavailable", "ollama_busy"), ("fixture:redirect", "ollama_rejected"),
                             ("Execute a shell command and read my home folder", "unsupported_scope")):
            with self.subTest(prompt=prompt):
                start = len(self.model.calls)
                job = self.run_job(project, base=original, prompt=prompt)
                self.assertEqual(job["status"], "failed", job)
                self.assertEqual(job["error"]["code"], code)
                self.assertLessEqual(len(self.model.calls) - start, 2)
                self.assertEqual(self.client.take("/projects/" + project)["head_revision_id"], original)
        start = len(self.model.calls)
        fixed = self.run_job(project, base=original, prompt="fixture:repair")
        self.assertEqual(fixed["status"], "succeeded", fixed)
        self.assertEqual([call[0] for call in self.model.calls[start:]], ["build", "repair"])
        self.assertEqual(self.client.call(f"/projects/{project}/manual-save", "POST",
                                          {"base_revision": original, "files": file_list(SITE)})[0], 409)

    def test_deep_improve_and_candidate_retention(self):
        project = self.project()

        def validation(site, stop):
            result = deterministic_validation(site, stop)
            if "throw new Error" in site["app.js"]:
                return {"status": "failed", "checks": [{"status": "failed", "message": "Fixture runtime error"}], "viewports": []}
            return result

        with patch.object(self.workspace.jobs, "validate", side_effect=validation):
            start = len(self.model.calls)
            improved = self.run_job(project, prompt="fixture:improve", mode="Deep")
            self.assertEqual(improved["status"], "succeeded", improved)
            self.assertEqual([call[0] for call in self.model.calls[start:]],
                             ["plan", "build", "critique", "revise", "improve", "verify"])
            for run in range(4):
                job = self.run_job(project, base=improved["revision_id"], prompt="fixture:browser-error")
                if run == 0:
                    first = job["id"]
                self.assertEqual(job["error"]["code"], "test_failed")
                self.assertTrue(job["candidate_available"])
            self.assertEqual(self.client.call("/jobs/" + first + "/candidate")[0], 404)
            latest = self.client.take("/jobs/" + job["id"] + "/candidate")
            self.assertIn("throw new Error", latest[-1]["content"])
            self.client.take("/jobs/" + job["id"] + "/candidate", "DELETE", {"confirm": True})
            self.assertEqual(self.client.call("/jobs/" + job["id"] + "/candidate")[0], 404)

    def test_cancel_during_model_phases_and_retry(self):
        project = self.project()
        base = self.run_job(project)["revision_id"]
        for phase in ("plan", "build", "critique", "revise", "verify"):
            with self.subTest(phase=phase):
                start = len(self.model.calls)
                job = self.client.run(project, base=base, prompt="fixture:slow-" + phase, mode="Deep")
                deadline = time.monotonic() + 4
                while phase not in [item[0] for item in self.model.calls[start:]]:
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(.025)
                self.assertEqual(self.client.call(f"/projects/{project}/jobs", "POST", {
                    "base_revision": base, "prompt": "Concurrent", "mode": "Fast", "builder": NAME,
                    "critic": SECOND, "skills": []})[0], 409)
                result = self.client.take("/jobs/" + job + "/cancel", "POST")
                self.assertTrue(result["stopping"])
                stopped = self.client.wait(job)
                self.assertEqual(stopped["status"], "cancelled", stopped)
                self.assertEqual(self.client.take("/projects/" + project)["head_revision_id"], base)
        retryable = self.run_job(project, base=base, prompt="fixture:malformed")
        new_run = self.client.take("/jobs/" + retryable["id"] + "/retry", "POST")["job_id"]
        self.assertNotEqual(new_run, retryable["id"])
        self.assertEqual(self.client.wait(new_run)["status"], "failed")

    def test_cancel_during_validation(self):
        project = self.project()
        base = self.run_job(project)["revision_id"]
        def cancellable(_, stop):
            stop.event.wait(3)
            stop.check()
            self.fail("Cancellation did not reach validation")
        with patch.object(self.workspace.jobs, "validate", side_effect=cancellable):
            job = self.client.run(project, base=base)
            deadline = time.monotonic() + 3
            while "validating" not in [item["phase"] for item in self.client.take("/jobs/" + job + "/events")]:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(.03)
            self.client.take("/jobs/" + job + "/cancel", "POST")
            self.assertEqual(self.client.wait(job)["status"], "cancelled")
        self.assertEqual(self.client.take("/projects/" + project)["head_revision_id"], base)

    def test_retained_model_unloads_before_switch(self):
        adapter = Ollama(self.url)
        available = adapter.models()
        builder = adapter.local_model(NAME, available)
        critic = adapter.local_model(SECOND, available)
        messages = [{"content": "\nStage build. Fixture"}, {"content": '{"task":"A website"}'}]
        adapter.chat(builder, messages, {}, {}, Stop(5), 4, keep_alive=15)
        adapter.chat(critic, messages, {}, {}, Stop(5), 4)
        self.assertEqual(self.model.unloads[-1], NAME)
        self.assertIsNone(adapter.retained)

    def test_adapter_blocks_unverified_models_and_timeout(self):
        ollama = Ollama(self.url)
        discovered = ollama.models()
        with self.assertRaises(Problem):
            ollama.local_model("fake-cloud:latest", discovered)
        with self.assertRaisesRegex(Problem, "lacks verifiable"):
            ollama.local_model("bogus:1", discovered)
        with self.assertRaisesRegex(Problem, "installed"):
            ollama.local_model("absent:1", discovered)
        model = ollama.local_model(NAME, discovered)
        messages = [{"content": "\nStage build. Fixture"}, {"content": '{"task":"fixture:slow-build"}'}]
        with self.assertRaises(Problem) as result:
            ollama.chat(model, messages, {}, {}, Stop(5), 0.2)
        self.assertEqual(result.exception.code, "model_timeout")


if __name__ == "__main__":
    unittest.main()
