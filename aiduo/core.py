"""Bounded inputs, local configuration and cooperative cancellation."""
import ipaddress
import json
import math
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
FILES = ("index.html", "styles.css", "app.js")
FILE_LIMIT = 128 * 1024
BODY_LIMIT = 2 * 1024 * 1024
MODE_LIMITS = {"Fast": (2048, 300), "Balanced": (3072, 900), "Deep": (4096, 1800)}
VIEWPORTS = {"desktop": (1280, 800), "mobile": (390, 844)}
KEYS = {"Tab", "Shift+Tab", "Enter", "Space", "Escape", "Backspace", "Delete",
        "ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight", "Home", "End"}


class Problem(Exception):
    def __init__(self, code, message, status=400, retryable=False):
        super().__init__(message)
        self.code, self.status, self.retryable = code, status, retryable

    def data(self):
        return {"code": self.code, "message": str(self), "retryable": self.retryable}


def strict_json(data):
    def object_pairs(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate keys")
        return result

    def invalid_constant(_):
        raise ValueError("Non-finite number")

    return json.loads(data, object_pairs_hook=object_pairs, parse_constant=invalid_constant)


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def fields(value, required=(), optional=()):
    if type(value) is not dict or not set(required) <= value.keys() <= set(required) | set(optional):
        raise Problem("invalid_fields", "Check the request fields.")
    return value


def string(value, limit, *, empty=False):
    if not isinstance(value, str) or "\0" in value or (not empty and not value.strip()):
        raise Problem("invalid_text", "Enter valid text.")
    try:
        size = len(value.encode("utf-8", errors="strict"))
    except UnicodeError:
        raise Problem("invalid_text", "Text must be UTF-8.") from None
    if size > limit:
        raise Problem("text_size", f"Text exceeds {limit} bytes.", 413)
    return value


def snapshot(items):
    if type(items) is not list or len(items) != len(FILES):
        raise Problem("file_contract", "Supply index.html, styles.css and app.js exactly once.")
    files = {}
    for item in items:
        fields(item, ("path", "content"))
        name = item["path"]
        if name not in FILES or name in files:
            raise Problem("file_contract", "Only the three exact root filenames are allowed.")
        files[name] = string(item["content"], FILE_LIMIT, empty=name != "index.html")
    return files


def file_list(files):
    return [{"path": name, "content": files[name]} for name in FILES]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id():
    return uuid4().hex


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{32}", value):
        raise Problem("not_found", "This item was not found.", 404)
    return value


def option(value, options):
    if not isinstance(value, str) or value not in options:
        raise Problem("invalid_choice", "Choose one of the listed options.")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise Problem("invalid_number", "The number is outside the allowed range.")
    return value


def number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise Problem("invalid_number", "The number is outside the allowed range.")
    return value


def local_address(value):
    try:
        url = urlsplit(value)
        host, port = url.hostname, url.port if url.port is not None else 80
        if host == "localhost":
            host = "127.0.0.1"
        if (url.scheme != "http" or url.username is not None or url.password is not None
                or url.path or "?" in value or "#" in value or not ipaddress.ip_address(host).is_loopback
                or not 1 <= port <= 65535 or any(c.isspace() or ord(c) < 32 for c in value)):
            raise ValueError
    except (ValueError, TypeError):
        raise Problem("ollama_url", "OLLAMA_URL must be an HTTP loopback address with no path.") from None
    return host, port


def trusted_origin(value):
    if not re.fullmatch(r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]+\.ts\.net", value):
        raise Problem("private_origin", "Use the exact HTTPS tailnet name under ts.net.")
    return value


def data_root():
    default = Path.home() / ".aiduo"
    if os.name == "nt" and "LOCALAPPDATA" in os.environ:
        default = Path(os.environ["LOCALAPPDATA"]) / "AI Duo"
    return Path(os.environ.get("AIDUO_DATA_DIR", str(default))).expanduser().absolute()


class Stop:
    def __init__(self, seconds):
        self.deadline = time.monotonic() + seconds
        self.event = threading.Event()
        self.lock = threading.Lock()
        self.callback = None

    def check(self):
        if self.event.is_set():
            raise Problem("cancelled", "Run cancelled.")
        if time.monotonic() >= self.deadline:
            raise Problem("timeout", "The run reached its time limit. Try a smaller model or a simpler task.", 503, True)

    def bind(self, callback):
        with self.lock:
            self.check()
            self.callback = callback

    def unbind(self):
        with self.lock:
            self.callback = None

    def cancel(self):
        with self.lock:
            self.event.set()
            if self.callback:
                self.callback()
