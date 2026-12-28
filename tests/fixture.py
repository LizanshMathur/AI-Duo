"""Deterministic test-only Ollama server and local workspace harness."""
import http.client
import json
import tempfile
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from aiduo.core import encode, file_list
from aiduo.server import Server, Workspace

SITE = {
    "index.html": """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Workshop</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="stylesheet" href="styles.css">
<script src="app.js" defer></script></head><body><main><h1>Workshop</h1>
<button id="toggle" type="button">Toggle theme</button><p id="state">Light theme</p>
<label for="visitor">Your name</label> <input id="visitor"><p id="echo">Waiting for input</p>
<section id="footer"><h2>Schedule</h2><p>Build and test a website.</p></section></main></body></html>""",
    "styles.css": """body{font:18px system-ui;margin:0;background:#f4f5ed;color:#172622}
main{max-width:42rem;margin:2rem auto;padding:clamp(1rem,4vw,2.5rem)}
h1{font-size:clamp(2rem,8vw,4rem);line-height:1.1;margin:0 0 1rem}
button,input{font:inherit;padding:.55rem .8rem;border:1px solid #6b8b80;border-radius:.4rem;max-width:100%}
button{background:#186658;color:white} label{display:block;margin-top:1.3rem;font-weight:600}
.dark{background:#172622;color:white} #footer{margin-top:1000px}""",
    "app.js": """const toggle = document.querySelector('#toggle');
toggle.addEventListener('click', () => {
  const dark = document.body.classList.toggle('dark');
  document.querySelector('#state').textContent = dark ? 'Dark theme' : 'Light theme';
});
document.querySelector('#visitor').addEventListener('input', event => {
  document.querySelector('#echo').textContent = event.target.value;
});""",
}
NAME = "qwen3:4b"
SECOND = "gemma3:4b"


class FixtureHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *_):
        pass

    def send_json(self, data):
        raw = encode(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/api/tags":
            self.send_json({"models": [
                {"name": model, "digest": "a" * 64, "size": 350000000, "details": {"format": "gguf"}}
                for model in (NAME, SECOND, "fake-cloud:latest", "bogus:1")]})
        elif self.path == "/api/version":
            self.send_json({"version": "0.40.16"})
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            self.post()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def post(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            self.send_json({"modelfile": "FROM /weights/sha256-" + "b" * 64, "details": {"format": "gguf"},
                            "capabilities": ["completion"] + (["thinking"] if request["model"] == NAME else []),
                            "model_info": {"general.architecture": "fixture"},
                            **({"remote_host": "dummy"} if request["model"] == "bogus:1" else {})})
            return
        if self.path == "/api/generate" and request.get("keep_alive") == 0:
            self.server.unloads.append(request["model"])
            self.send_json({"model": request["model"], "done": True, "done_reason": "unload"})
            return
        if self.path != "/api/chat":
            self.send_error(404)
            return
        messages = request["messages"]
        task = json.loads(messages[1]["content"])
        stage = messages[0]["content"].split("\nStage ")[1].split(".")[0]
        self.server.calls.append((stage, request, task))
        prompt = task["task"]
        if "fixture:unavailable" in prompt:
            self.send_error(503)
            return
        if "fixture:redirect" in prompt:
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:1/")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        if f"fixture:slow-{stage}" in prompt:
            self.wfile.write(b'{"done":false,"message":{"thinking":"private fixture trace"}}\n')
            self.wfile.flush()
            self.server.exit.wait(25)
        if "fixture:truncated" in prompt:
            self.wfile.write(b'{"done":false,"message":{"content":"{"}}\n')
            return
        if "fixture:oversize" in prompt:
            self.wfile.write(b"x" * (128 * 1024 + 5) + b"\n")
            return
        output = dict(summary="Prepared website checks.")
        if stage == "plan":
            output = {"requirements": ["Show body"], "steps": ["Create website"], "checks": ["Toggle theme"]}
        elif stage == "critique":
            output["findings"] = [{"severity": "info", "path": "app.js", "description": "Review toggle.",
                                   "suggestion": "Keep theme interaction."}]
        elif stage == "verify":
            output["remaining_limitations"] = ["Run manual interaction tests."]
        else:
            source = SITE.copy()
            if "rename fixture" in prompt:
                source["index.html"] = source["index.html"].replace("Workshop", "Updated workshop")
            if "fixture:browser-error" in prompt or ("fixture:improve" in prompt and stage in {"build", "revise"}):
                source["app.js"] = "throw new Error('Example check');"
            output["files"] = file_list(source)
            if "fixture:escaping" in prompt:
                output["files"][0]["path"] = "../index.html"
        content = encode(output)
        if ("fixture:malformed" in prompt or ("fixture:repair" in prompt and stage == "build")):
            content = "not JSON"
        for pos in range(0, len(content), 64):
            block = {"done": False, "message": {"content": content[pos:pos + 64], "thinking": "private fixture trace"}}
            self.wfile.write(encode(block).encode() + b"\n")
        self.wfile.write(b'{"done":true,"done_reason":"stop","message":{"content":""},"eval_count":40}\n')


@contextmanager
def fixture():
    model = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    model.daemon_threads = True
    model.calls, model.unloads, model.exit = [], [], threading.Event()
    thread = threading.Thread(target=model.serve_forever, daemon=True)
    thread.start()
    try:
        yield model, "http://127.0.0.1:" + str(model.server_port)
    finally:
        model.exit.set()
        model.shutdown()
        model.server_close()
        thread.join()


@contextmanager
def workspace_http(url, directory=None, private=None):
    with tempfile.TemporaryDirectory(prefix="aiduo-fixture-") as temp:
        workspace = Workspace(directory or temp, url)
        server = Server(workspace, 0, private)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield workspace, server
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
            workspace.close()


class Client:
    def __init__(self, port, origin=None):
        self.port = port
        self.origin = origin or "http://127.0.0.1:" + str(port)
        self.cookies = ""
        self.csrf = ""

    def call(self, path, method="GET", data=None, extra=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=35)
        headers = {"Host": self.origin.split("://")[1]}
        if self.cookies:
            headers["Cookie"] = self.cookies
        body = None
        if method != "GET":
            headers.update({"Content-Type": "application/json", "Origin": self.origin, "X-AIDuo-CSRF": self.csrf})
            body = encode(data if data is not None else {}).encode()
        headers.update(extra or {})
        try:
            conn.request(method, "/api/v1" + path, body, headers)
            response = conn.getresponse()
            result = response.read()
            if response.getheader("Content-Type", "").startswith("application/json"):
                result = json.loads(result)
            return response.status, result, dict(response.getheaders())
        finally:
            conn.close()

    def take(self, *args, **kwargs):
        status, data, headers = self.call(*args, **kwargs)
        if status == 429 and data["error"]["code"] == "request_rate":
            time.sleep(1.05)
            status, data, headers = self.call(*args, **kwargs)
        if not 200 <= status < 300:
            raise AssertionError(f"HTTP {status}: {data}")
        return data

    def pair(self, code):
        status, data, headers = self.call("/session/pair", "POST", {"code": code})
        if status != 200:
            raise AssertionError(data)
        self.cookies = headers["Set-Cookie"].split(";")[0]
        self.csrf = data["csrf"]
        return headers["Set-Cookie"]

    def run(self, project, base=None, prompt="Build a website", mode="Fast", critic=SECOND, skills=None):
        return self.take(f"/projects/{project}/jobs", "POST", {"base_revision": base, "prompt": prompt,
                         "mode": mode, "builder": NAME, "critic": critic, "skills": skills or []})["job_id"]

    def wait(self, job, timeout=35):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            run = self.take("/jobs/" + job)
            if run["status"] in {"succeeded", "failed", "cancelled", "interrupted"}:
                return run
            time.sleep(0.075)
        raise AssertionError("Run did not finish before the test deadline")
