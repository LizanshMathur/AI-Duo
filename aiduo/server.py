"""Loopback HTTP workspace with explicit routes and session boundaries."""
import hmac
import ipaddress
import os
import re
import secrets
import shutil
import sqlite3
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .browser import PREVIEW_IDLE, WORKER_INPUT, WORKER_START, Worker, browser_available, frame, interaction
from .core import (BODY_LIMIT, MODE_LIMITS, ROOT, VIEWPORTS, Problem, Stop, encode, fields, file_list, identifier,
                   integer, new_id, now, option, snapshot, strict_json, string, trusted_origin)
from .jobs import Jobs
from .ollama import Ollama, allowed_name
from .policy import static_checks
from .skills import Skills, manifest
from .store import Store

PREFIX = "/api/v1"
DEFAULTS = {"builder": "qwen3:4b", "critic": "gemma3:4b", "mode": "Balanced", "theme": "light",
            "profile": 4096, "timeout": 180, "keep_alive": 0, "last_project": None}
ASSETS = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
          "/app.js": ("app.js", "text/javascript"), "/api.js": ("api.js", "text/javascript")}
APP_POLICY = ("default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
              "img-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'")
PAIR_AGE = 600
SESSION_AGE = 8 * 3600


class Sessions:
    def __init__(self):
        self.code = secrets.token_urlsafe(12)
        self.until = time.monotonic() + PAIR_AGE
        self.lock = threading.Lock()
        self.attempts = deque()
        self.tokens = {}

    def pair(self, code, origin):
        with self.lock:
            current = time.monotonic()
            while self.attempts and self.attempts[0] < current - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 8:
                raise Problem("pair_rate", "Wait one minute before trying another pairing code.", 429, True)
            self.attempts.append(current)
            if not self.code or current >= self.until:
                raise Problem("pair_expired", "Restart AI Duo to print a fresh one-use pairing code.", 401)
            if not hmac.compare_digest(code.encode("utf-8"), self.code.encode("ascii")):
                raise Problem("pair_invalid", "The code does not match the one in your terminal.", 401)
            token = secrets.token_urlsafe(32)
            meta = {"csrf": secrets.token_urlsafe(32), "expiry": int(time.time()) + SESSION_AGE, "origin": origin}
            self.tokens[token] = (current + SESSION_AGE, meta)
            self.code = ""
            return token, meta

    def read(self, token, origin):
        with self.lock:
            record = self.tokens.get(token)
            if not record or record[0] < time.monotonic() or record[1]["origin"] != origin:
                raise Problem("pair_required", "Pair this browser using the code in the AI Duo terminal.", 401)
            return record[1]

    def revoke(self, token):
        with self.lock:
            self.tokens.pop(token, None)


class Previews:
    def __init__(self):
        self.lock = threading.RLock()
        self.items = {}
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.expire, daemon=True)
        self.thread.start()

    def expire(self):
        while not self.stop.wait(10):
            with self.lock:
                for key, item in list(self.items.items()):
                    if item["until"] < time.monotonic():
                        self.close(key)

    def close(self, key=None):
        with self.lock:
            keys = list(self.items) if key is None else [key]
            for token in keys:
                item = self.items.pop(token, None)
                if item:
                    item["worker"].close()

    def shutdown(self):
        self.stop.set()
        self.close()

    def start(self, token, project, revision, viewport):
        with self.lock:
            self.close()
            item = {"id": new_id(), "worker": Worker(), "viewport": viewport, "until": time.monotonic() + PREVIEW_IDLE,
                    "project_id": project, "revision_id": revision, "last_input": 0, "image": None, "checks": []}
            self.items[token] = item
            return item

    def get(self, token, preview):
        item = self.items.get(token)
        if not item or item["id"] != identifier(preview) or item["until"] < time.monotonic():
            raise Problem("preview_closed", "This preview is closed. Open it again.", 404)
        return item

    def update(self, token, item, action, timeout):
        try:
            result = item["worker"].call(action, Stop(timeout), timeout)
            image = frame(result)
        except Problem as error:
            if error.code != "preview_busy":
                with self.lock:
                    if self.items.get(token) is item:
                        self.close(token)
            raise
        with self.lock:
            self.get(token, item["id"])
            item.update(viewport=result["viewport"], image=image, checks=result["checks"],
                        until=time.monotonic() + PREVIEW_IDLE)
            return {key: item[key] for key in ("id", "viewport", "checks", "project_id", "revision_id")}


class Workspace:
    def __init__(self, data, ollama_url):
        self.ollama = Ollama(ollama_url)
        self.store = Store(data)
        try:
            self.defaults = DEFAULTS.copy()
            for key in ("builder", "critic"):
                value = os.environ.get(key.upper(), self.defaults[key])
                if not allowed_name(value):
                    raise Problem("model_name", f"{key.upper()} must name a local Ollama tag.")
                self.defaults[key] = value
            self.skills = Skills(self.store)
            self.sessions = Sessions()
            self.previews = Previews()
            self.jobs = Jobs(self.store, self.ollama, self.previews.close)
            self.setup_lock = threading.Lock()
            self.setup_cache = (0, {})
        except BaseException:
            self.store.close()
            raise

    def close(self):
        self.jobs.shutdown()
        self.previews.shutdown()
        self.store.close()

    def settings(self):
        prefs = self.defaults.copy()
        with self.store.db() as db:
            for row in db.execute("SELECT * FROM preferences"):
                if row["key"] in prefs:
                    prefs[row["key"]] = strict_json(row["value"])
        return prefs

    def patch_settings(self, data):
        fields(data, optional=DEFAULTS)
        for key, value in data.items():
            if key in {"builder", "critic"} and not allowed_name(value):
                raise Problem("model_name", "Choose an installed local model name.")
            if key == "mode":
                option(value, MODE_LIMITS)
            if key == "theme":
                option(value, ("light", "dark"))
            if key == "profile" and (type(value) is not int or value not in (4096, 8192)):
                raise Problem("context_size", "Choose the 4096 or 8192 local profile.")
            if key == "timeout":
                integer(value, 15, 600)
            if key == "keep_alive":
                integer(value, 0, 60)
        with self.store.db(True) as db:
            if data.get("last_project") is not None:
                self.store.project(db, data["last_project"])
            for key, value in data.items():
                db.execute("INSERT INTO preferences VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                           (key, encode(value)))
        return self.settings()

    def setup(self):
        with self.setup_lock:
            ts = time.monotonic()
            if ts - self.setup_cache[0] < 3:
                return self.setup_cache[1]
            stop = Stop(12)
            detected = []
            warnings = []
            version = None
            reachable = False
            try:
                version = string(self.ollama.request("/api/version", stop=stop).get("version"), 64)
                reachable = True
                models = self.ollama.models(stop)
                for model in models:
                    try:
                        detected.append(self.ollama.local_model(model["name"], models, stop))
                    except Problem as error:
                        if error.code == "timeout":
                            raise
                if not detected:
                    warnings.append("Install a verifiable local completion model before building.")
            except Problem as error:
                warnings.append(str(error))
            installed = browser_available()
            if not installed:
                warnings.append("The pinned Chromium runtime is missing.")
            storage = shutil.disk_usage(self.store.root)
            if storage.free < 6 * 1024**3:
                warnings.append("Free storage is low. Check available space before downloading models or saving projects.")
            size = 0
            for folder, dirs, names in os.walk(self.store.root, followlinks=False):
                for name in names:
                    try:
                        info = os.lstat(os.path.join(folder, name))
                        size += info.st_size
                    except OSError:
                        continue
            result = {"ollama": reachable, "ollama_version": version, "models": detected, "browser": installed,
                      "warnings": warnings, "free_bytes": storage.free, "data_bytes": size, "data_dir": str(self.store.root),
                      "python": ".".join(str(v) for v in __import__("sys").version_info[:3]),
                      "commands": ["ollama serve", "ollama pull qwen3:4b", "ollama pull gemma3:4b",
                                   "python -m playwright install chromium"]}
            self.setup_cache = (ts, result)
            return result

    def dispatch(self, method, parts, query, body, token):
        if parts == ["setup"] and method == "GET":
            return self.setup()
        if parts == ["settings"]:
            if method == "GET":
                return self.settings()
            if method == "PATCH":
                return self.patch_settings(body)
        if parts == ["diagnostics"]:
            if method == "GET":
                with self.store.db() as db:
                    return [dict(row) for row in db.execute("SELECT timestamp,code FROM diagnostics ORDER BY id DESC LIMIT 200")]
            if method == "DELETE":
                fields(body, ("confirm",))
                self.confirm(body)
                with self.store.db(True) as db:
                    db.execute("DELETE FROM diagnostics")
                return {"cleared": True}
        if parts[:1] == ["projects"]:
            return self.projects(method, parts[1:], body)
        if parts[:1] == ["jobs"] and len(parts) >= 2:
            return self.job_route(method, parts[1], parts[2:], query, body)
        if parts[:1] == ["skills"]:
            return self.skill_route(method, parts[1:], body)
        if parts[:1] == ["previews"]:
            return self.preview_route(method, parts[1:], body, token)
        raise Problem("route_missing", "This operation was not found.", 404)

    @staticmethod
    def confirm(body):
        if body.get("confirm") is not True:
            raise Problem("confirm_required", "Confirm this action first.")

    def projects(self, method, suffix, body):
        if not suffix:
            if method == "GET":
                with self.store.db() as db:
                    return [dict(row) for row in db.execute("SELECT * FROM projects ORDER BY updated_at DESC,rowid DESC")]
            if method == "POST":
                fields(body, ("title",))
                return (201, self.store.create(string(body["title"], 120).strip()))
        else:
            project = identifier(suffix[0])
            parts = suffix[1:]
            if not parts:
                if method == "GET":
                    with self.store.db() as db:
                        return self.store.project(db, project)
                if method in {"PATCH", "DELETE"}:
                    with self.store.lock:
                        if self.jobs.active:
                            raise Problem("busy", "Wait for the active run before changing projects.", 409, True)
                        if method == "PATCH":
                            fields(body, ("title", "expected_head"))
                            with self.store.db(True) as db:
                                self.store.expect(db, project, body["expected_head"])
                                db.execute("UPDATE projects SET title=?,updated_at=? WHERE id=?",
                                           (string(body["title"], 120).strip(), now(), project))
                                return self.store.project(db, project)
                        fields(body, ("confirm", "expected_head"))
                        self.confirm(body)
                        self.previews.close()
                        self.store.delete(project, body["expected_head"])
                        return {"deleted": True}
            if parts[:1] == ["revisions"] and method == "GET":
                if len(parts) == 1:
                    with self.store.db() as db:
                        self.store.project(db, project)
                        return [dict(row) for row in db.execute(
                            "SELECT id,parent_id,created_at,origin,summary,job_id FROM revisions WHERE project_id=? "
                            "ORDER BY created_at DESC,rowid DESC", (project,))]
                if len(parts) == 2:
                    return self.store.read_revision(project, parts[1])
                if len(parts) == 3 and parts[2] == "export":
                    return (200, self.store.export(project, parts[1]), "application/zip",
                            {"Content-Disposition": 'attachment; filename="ai-duo-site.zip"'})
            if parts == ["jobs"] and method == "GET":
                return self.jobs.history(project)
            if parts == ["jobs"] and method == "POST":
                fields(body, ("base_revision", "prompt", "mode", "builder", "critic", "skills"))
                if not allowed_name(body["builder"]) or not allowed_name(body["critic"]):
                    raise Problem("model_name", "Choose installed local models.")
                prefs = self.settings()
                request = dict(prompt=string(body["prompt"], 32 * 1024), mode=option(body["mode"], MODE_LIMITS),
                               builder=body["builder"], critic=body["critic"], skills=self.skills.select(body["skills"]),
                               profile=prefs["profile"], timeout=prefs["timeout"], keep_alive=prefs["keep_alive"])
                return (202, self.jobs.submit(project, body["base_revision"], "ai", request))
            if parts == ["manual-save"] and method == "POST":
                fields(body, ("base_revision", "files"))
                return (202, self.jobs.submit(project, body["base_revision"], "manual",
                                               {"files": file_list(snapshot(body["files"]))}))
            if parts == ["restore"] and method == "POST":
                fields(body, ("revision_id", "expected_head"))
                self.store.read_revision(project, body["revision_id"])
                return (202, self.jobs.submit(project, body["expected_head"], "restore", {"revision_id": body["revision_id"]}))
        raise Problem("route_missing", "This project operation was not found.", 404)

    def job_route(self, method, job, parts, query, body):
        if not parts and method == "GET":
            return self.jobs.read(job)
        if parts == ["events"] and method == "GET":
            try:
                params = parse_qs(query, strict_parsing=True) if query else {"after": ["0"]}
                if params.keys() != {"after"} or len(params["after"]) != 1:
                    raise ValueError
                after = integer(int(params["after"][0]), 0, 10**8)
            except ValueError:
                raise Problem("event_cursor", "Use a valid event cursor.") from None
            return self.jobs.events(job, after)
        if parts == ["cancel"] and method == "POST":
            fields(body)
            self.jobs.cancel(job)
            return {"stopping": True}
        if parts == ["retry"] and method == "POST":
            fields(body, optional=("use_candidate",))
            choice = body.get("use_candidate", False)
            if type(choice) is not bool:
                raise Problem("invalid_choice", "Choose a valid retry option.")
            return (202, self.jobs.retry(job, choice))
        if parts == ["candidate"]:
            if method == "GET":
                return self.jobs.candidate(job)
            if method == "DELETE":
                fields(body, ("confirm",))
                self.confirm(body)
                self.jobs.discard(job)
                return {"discarded": True}
        raise Problem("route_missing", "This run operation was not found.", 404)

    def skill_route(self, method, parts, body):
        if not parts and method == "GET":
            return self.skills.catalog()
        if parts == ["recommend"] and method == "POST":
            fields(body, ("prompt", "project_type"))
            return self.skills.recommend(string(body["prompt"], 32 * 1024, empty=True),
                                         string(body["project_type"], 80, empty=True))
        if parts == ["inspect"] and method == "POST":
            fields(body, ("markdown",))
            return dict(manifest(body["markdown"]), source="imported")
        if parts == ["import"] and method == "POST":
            fields(body, ("markdown",))
            return (201, self.skills.import_text(body["markdown"]))
        if parts == ["install"] and method == "POST":
            fields(body, ("id", "version"))
            return self.skills.install(body["id"], body["version"])
        if len(parts) == 2:
            if method == "GET":
                return self.skills.get(*parts)
            if method == "PATCH":
                fields(body, ("enabled",))
                if type(body["enabled"]) is not bool:
                    raise Problem("invalid_choice", "Choose enabled or disabled.")
                self.skills.change(*parts, body["enabled"])
                return self.skills.get(*parts)
            if method == "DELETE":
                fields(body, ("confirm",))
                self.confirm(body)
                self.skills.change(*parts)
                return {"removed": True}
        raise Problem("route_missing", "This skill operation was not found.", 404)

    def preview_route(self, method, parts, body, token):
        if not parts and method == "POST":
            fields(body, ("project_id", "revision_id", "viewport"))
            viewport = option(body["viewport"], VIEWPORTS)
            with self.store.lock:
                if self.jobs.active:
                    raise Problem("busy", "Wait for validation to finish before opening preview.", 409, True)
                entry = self.store.read_revision(body["project_id"], body["revision_id"])
                files = snapshot(entry["files"])
                if (entry["validation"]["status"] != "passed"
                        or any(c["status"] == "failed" for c in static_checks(files))):
                    raise Problem("preview_unsafe", "The revision must pass the current source policy.", 409)
                item = self.previews.start(token, body["project_id"], body["revision_id"], viewport)
            result = self.previews.update(token, item, {"action": "open", "files": files, "viewport": viewport}, WORKER_START)
            return (201, result)
        if parts:
            with self.previews.lock:
                item = self.previews.get(token, parts[0])
                if len(parts) == 1 and method == "DELETE":
                    fields(body)
                    self.previews.close(token)
                    return {"closed": True}
                if parts[1:] == ["frame"] and method == "GET" and item["image"]:
                    return (200, item["image"], "image/png", {"X-AIDuo-Viewport": item["viewport"]})
                if parts[1:] == ["input"] and method == "POST":
                    current = time.monotonic()
                    if current - item["last_input"] < 0.075:
                        raise Problem("preview_rate", "Wait briefly between preview actions.", 429, True)
                    item["last_input"] = current
                    action = interaction(body, item["viewport"])
                else:
                    raise Problem("route_missing", "This preview operation was not found.", 404)
            return self.previews.update(token, item, action, WORKER_INPUT)
        raise Problem("route_missing", "This preview operation was not found.", 404)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 24

    def __init__(self, workspace, port, private=None):
        self.workspace = workspace
        self.private = trusted_origin(private) if private else None
        self.slots = threading.BoundedSemaphore(24)
        self.rate_lock = threading.Lock()
        self.api_times = deque()
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = "http://127.0.0.1:" + str(self.server_port)

    def get_request(self):
        client, addr = super().get_request()
        client.settimeout(8)
        return client, addr

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, addr):
        try:
            super().process_request_thread(request, addr)
        finally:
            self.slots.release()

    def rate(self):
        with self.rate_lock:
            ts = time.monotonic()
            while self.api_times and self.api_times[0] < ts - 1:
                self.api_times.popleft()
            if len(self.api_times) >= 40:
                raise Problem("request_rate", "Too many requests. Wait briefly and retry.", 429, True)
            self.api_times.append(ts)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "AI-Duo"
    sys_version = ""

    def log_message(self, *_):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": {"code": "http_request", "message": "Invalid HTTP request.", "retryable": False}})

    def one(self, name):
        values = self.headers.get_all(name, [])
        if len(values) > 1:
            raise Problem("duplicate_header", "Duplicate request header.")
        return values[0] if values else None

    def origin(self):
        host = self.one("Host")
        if not ipaddress.ip_address(self.client_address[0]).is_loopback:
            raise Problem("host_denied", "Only local connections are allowed.", 403)
        if host == self.server.origin.split("://")[1]:
            origin = self.server.origin
        elif self.server.private and host == self.server.private.split("://")[1]:
            origin = self.server.private
        else:
            raise Problem("host_denied", "Open the exact address printed by AI Duo.", 403)
        forwarded = self.one("Forwarded")
        proxy_host = self.one("X-Forwarded-Host")
        proxy_scheme = self.one("X-Forwarded-Proto")
        proxy_for = self.one("X-Forwarded-For")
        if (forwarded is not None or (proxy_host is not None and proxy_host != host)
                or (proxy_scheme is not None and (origin != self.server.private or proxy_scheme != "https"))
                or (origin != self.server.private and (proxy_host is not None or proxy_for is not None))
                or (proxy_for is not None and ("," in proxy_for or not re.fullmatch(r"[0-9a-fA-F:.]+", proxy_for)))):
            raise Problem("proxy_header", "Invalid reverse proxy headers.", 403)
        if self.one("Origin") not in (None, origin):
            raise Problem("origin_denied", "The browser origin is outside this workspace.", 403)
        return origin

    def body(self):
        if self.one("Transfer-Encoding") is not None:
            raise Problem("bad_body", "Send a bounded JSON request.")
        content_type = self.one("Content-Type")
        size = self.one("Content-Length")
        if not content_type or content_type.lower().replace(" ", "") not in ("application/json", "application/json;charset=utf-8"):
            raise Problem("content_type", "Send application/json.", 415)
        if not size or not re.fullmatch(r"[0-9]{1,9}", size):
            raise Problem("bad_body", "Send a JSON body with its length.")
        length = int(size)
        if length > BODY_LIMIT:
            raise Problem("body_size", "This request is too large.", 413)
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError
            data = strict_json(raw.decode("utf-8"))
            if type(data) is not dict:
                raise ValueError
            return data
        except (ValueError, RecursionError, TimeoutError):
            raise Problem("invalid_json", "Send a valid JSON object.") from None

    def reply(self, status, data, mime="application/json", extra=None):
        if mime == "application/json":
            data = encode(data).encode("utf-8")
        self.close_connection = True
        try:
            self.send_response(status)
            self.send_header("Content-Type", mime + ("; charset=utf-8" if mime.startswith("text/") or mime == "application/json" else ""))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Connection", "close")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy", APP_POLICY)
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)
        except OSError:
            pass

    def route(self):
        workspace = self.server.workspace
        origin = self.origin()
        if not self.path.startswith("/") or self.path.startswith("//") or len(self.path) > 2048:
            raise Problem("path_denied", "Invalid request path.")
        target = urlsplit(self.path)
        path = target.path
        if not re.fullmatch(r"/[A-Za-z0-9/._-]*", path) or any(p in {".", ".."} for p in path.split("/")):
            raise Problem("path_denied", "Invalid request path.")
        if self.command == "GET" and not target.query:
            if path == "/health":
                return {"status": "ok"}
            if path in ASSETS:
                filename, mime = ASSETS[path]
                return (200, (ROOT / "web" / filename).read_bytes(), mime)
        if not path.startswith(PREFIX + "/") or target.fragment:
            raise Problem("route_missing", "This operation was not found.", 404)
        self.server.rate()
        if self.command != "GET" and self.one("Origin") != origin:
            raise Problem("origin_denied", "Open the workspace from its exact browser address.", 403)
        if target.query and not re.fullmatch(r"/api/v1/jobs/[a-f0-9]{32}/events", path):
            raise Problem("invalid_query", "This operation does not accept a query.")
        parts = path.removeprefix(PREFIX + "/").split("/")
        secure = origin.startswith("https:")
        name = "__Host-aiduo" if secure else "aiduo"
        flags = "; Path=/; HttpOnly; SameSite=Strict" + ("; Secure" if secure else "")
        if parts == ["session", "pair"] and self.command == "POST":
            code = string(fields(self.body(), ("code",))["code"], 128)
            token, meta = workspace.sessions.pair(code, origin)
            return (200, meta, "application/json", {"Set-Cookie": f"{name}={token}{flags}; Max-Age={SESSION_AGE}"})
        cookies = [item.strip().removeprefix(name + "=") for item in (self.one("Cookie") or "").split(";")
                   if item.strip().startswith(name + "=")]
        token = cookies[0] if len(cookies) == 1 else ""
        meta = workspace.sessions.read(token, origin)
        if self.command != "GET":
            supplied = (self.one("X-AIDuo-CSRF") or "").encode("utf-8")
            if not hmac.compare_digest(supplied, meta["csrf"].encode("ascii")):
                raise Problem("csrf_denied", "The session check failed. Pair again or reload the workspace.", 403)
        if parts == ["session"] and self.command == "GET":
            return meta
        body = self.body() if self.command != "GET" else {}
        if parts == ["session", "logout"] and self.command == "POST":
            fields(body)
            workspace.sessions.revoke(token)
            workspace.previews.close(token)
            return (200, {"signed_out": True}, "application/json", {"Set-Cookie": f"{name}={flags}; Max-Age=0"})
        return workspace.dispatch(self.command, parts, target.query, body, token)

    def handle_route(self):
        try:
            result = self.route()
            self.reply(*result) if isinstance(result, tuple) else self.reply(200, result)
        except Problem as error:
            self.reply(error.status, {"error": error.data()})
        except (OSError, sqlite3.Error):
            self.server.workspace.store.log("storage_error")
            self.reply(503, {"error": Problem("storage_error", "Check workspace storage and permissions.", 503, True).data()})
        except (ValueError, RecursionError):
            self.reply(400, {"error": Problem("invalid_request", "Check the request format.").data()})
        except Exception:
            self.server.workspace.store.log("server_error")
            self.reply(500, {"error": Problem("server_error", "The workspace could not finish this action.", 500, True).data()})

    do_GET = do_POST = do_PATCH = do_DELETE = handle_route
