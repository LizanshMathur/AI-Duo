"""Bounded worker IPC and an exclusive Chromium lease for modest machines."""
import base64
import os
import queue
import signal
import subprocess
import sys
import tempfile
import threading
import time

from .core import KEYS, ROOT, VIEWPORTS, Problem, Stop, encode, fields, integer, number, option, strict_json, string
from .policy import check, static_checks

MAX_REPLY = 10 * 1024 * 1024
WORKER_START = 23
WORKER_INPUT = 7
PREVIEW_IDLE = 180


def browser_available():
    try:
        import importlib.util
        from pathlib import Path
        spec = importlib.util.find_spec("playwright")
        if not spec:
            return False
        driver = Path(spec.origin).parent / "driver" / "package"
        browsers = strict_json((driver / "browsers.json").read_bytes())
        revision = next(b["revision"] for b in browsers["browsers"] if b["name"] == "chromium-headless-shell")
        cache = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        if cache == "0":
            root = driver / ".local-browsers"
        elif cache:
            root = Path(cache)
        elif sys.platform == "darwin":
            root = Path.home() / "Library/Caches/ms-playwright"
        elif os.name == "nt":
            root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ms-playwright"
        else:
            root = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "ms-playwright"
        return (root / f"chromium_headless_shell-{revision}" / "INSTALLATION_COMPLETE").is_file()
    except (OSError, ValueError, KeyError, StopIteration):
        return False


class Worker:
    def __init__(self):
        options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        # The browser inherits only runtime configuration, without application credentials.
        keep = {"PATH", "HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "SYSTEMROOT", "WINDIR",
                "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL", "DISPLAY", "WAYLAND_DISPLAY",
                "XDG_RUNTIME_DIR", "XDG_CACHE_HOME", "PLAYWRIGHT_BROWSERS_PATH",
                "DYLD_FALLBACK_LIBRARY_PATH", "LD_LIBRARY_PATH"}
        env = {k: v for k, v in os.environ.items() if k.upper() in keep}
        self.temp = tempfile.TemporaryDirectory(prefix="aiduo-chromium-")
        env.update(TMPDIR=self.temp.name, TEMP=self.temp.name, TMP=self.temp.name)
        self.proc = subprocess.Popen([sys.executable, "-u", "-m", "aiduo.worker"], cwd=ROOT, env=env,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **options)
        self.output = queue.Queue(maxsize=2)
        self.lock = threading.Lock()
        self.close_lock = threading.Lock()
        self.closed = False
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        try:
            while line := self.proc.stdout.readline(MAX_REPLY + 1):
                if len(line) > MAX_REPLY:
                    break
                self.output.put_nowait(line)
        except (OSError, ValueError, queue.Full):
            pass
        finally:
            try:
                self.output.put_nowait(None)
            except queue.Full:
                pass

    def close(self, force=False):
        with self.close_lock:
            if self.closed:
                return
            self.closed = True
            if not force and self.proc.poll() is None:
                try:
                    self.proc.stdin.close()
                    self.proc.wait(timeout=1.0)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            try:
                if self.proc.poll() is not None:
                    pass
                elif os.name == "nt":
                    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
                    subprocess.run([path, "/PID", str(self.proc.pid), "/T", "/F"], check=False, timeout=4,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    os.killpg(self.proc.pid, signal.SIGKILL)
            except (OSError, subprocess.TimeoutExpired):
                if self.proc.poll() is None:
                    self.proc.kill()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.temp.cleanup()

    def call(self, data, stop, timeout):
        cutoff = min(stop.deadline, time.monotonic() + timeout)
        if not self.lock.acquire(timeout=0.2):
            raise Problem("preview_busy", "Wait for the current preview action.", 429, True)
        timer = threading.Timer(max(0, cutoff - time.monotonic()), self.close, kwargs={"force": True})
        timer.daemon = True
        try:
            stop.bind(lambda: self.close(force=True))
            timer.start()
            if self.closed:
                raise Problem("preview_closed", "The preview closed. Open it again.", 409)
            self.proc.stdin.write(encode(data).encode("ascii") + b"\n")
            self.proc.stdin.flush()
            while time.monotonic() < cutoff:
                stop.check()
                try:
                    line = self.output.get(timeout=0.1)
                except queue.Empty:
                    continue
                if line is None:
                    stop.check()
                    if time.monotonic() >= cutoff:
                        raise Problem("browser_timeout", "The page reached the Chromium time limit.", 503, True)
                    raise Problem("browser_unavailable", "The Chromium worker stopped. Check the browser installation.", 503, True)
                message = strict_json(line)
                if message.get("error"):
                    code = message["error"]
                    diagnostic = {
                        "browser_unavailable": "Chromium could not start with its sandbox. Install it and check system dependencies.",
                        "browser_timeout": "The page stopped responding in Chromium.",
                        "browser_failure": "Chromium could not finish rendering or interacting with the page.",
                        "frame_size": "The rendered frame exceeds the screenshot limit.",
                        "preview_blocked": " ".join(message.get("findings", [])),
                    }
                    raise Problem(code, diagnostic.get(code, "Chromium could not render this page."), 503, True)
                return message
            raise Problem("browser_timeout", "The page reached the Chromium time limit.", 503, True)
        except (BrokenPipeError, OSError, ValueError):
            stop.check()
            if time.monotonic() >= cutoff:
                raise Problem("browser_timeout", "The page reached the Chromium time limit.", 503, True) from None
            raise Problem("browser_unavailable", "The Chromium worker could not respond.", 503, True) from None
        finally:
            timer.cancel()
            stop.unbind()
            self.lock.release()


def validate(files, stop):
    report = {"status": "failed", "checks": static_checks(files), "viewports": []}
    if any(row["status"] == "failed" for row in report["checks"]):
        return report
    if not browser_available():
        report["status"] = "unavailable"
        report["checks"].append(check("unavailable", "Install the pinned Chromium with python -m playwright install chromium."))
        return report
    worker = Worker()
    try:
        result = worker.call({"action": "validate", "files": files}, stop, WORKER_START + WORKER_INPUT)
        report["checks"].extend(result["checks"])
        report["viewports"] = result["viewports"]
        report["chromium"] = result["chromium"]
        report["status"] = "failed" if any(row["status"] == "failed" for row in report["checks"]) else "passed"
    except Problem as error:
        if error.code in {"cancelled", "timeout"}:
            raise
        report["status"] = "unavailable" if error.code == "browser_unavailable" else "failed"
        report["checks"].append(check(report["status"], str(error)))
    finally:
        worker.close()
    return report


def interaction(data, viewport):
    operation = option(fields(data, ("action",), ("x", "y", "dx", "dy", "text", "key", "viewport"))["action"],
                       ("click", "tap", "scroll", "type", "key", "resize", "refresh"))
    width, height = VIEWPORTS[viewport]
    if operation in {"click", "tap"}:
        fields(data, ("action", "x", "y"))
        number(data["x"], 0, width - 1)
        number(data["y"], 0, height - 1)
    elif operation == "scroll":
        fields(data, ("action", "dx", "dy"))
        integer(data["dx"], -1200, 1200)
        integer(data["dy"], -1200, 1200)
    elif operation == "type":
        fields(data, ("action", "text"))
        string(data["text"], 512)
    elif operation == "key":
        fields(data, ("action", "key"))
        option(data["key"], KEYS)
    elif operation == "resize":
        fields(data, ("action", "viewport"))
        option(data["viewport"], VIEWPORTS)
    else:
        fields(data, ("action",))
    return data


def frame(result):
    return base64.b64decode(result["png"], validate=True)
