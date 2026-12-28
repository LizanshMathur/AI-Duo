"""Direct Ollama transport. No proxies, redirects, tools, or cloud models."""
import http.client
import re
import socket
import threading
import time
from contextlib import contextmanager

from .core import Problem, Stop, encode, local_address, strict_json

MODEL = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,58}(?:/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,58})?(?::[A-Za-z0-9][A-Za-z0-9_.-]{0,48})?")
WEIGHT = re.compile(r"sha256[-:][a-f0-9]{64}")
RESPONSE_LIMIT = 1024 * 1024
CHUNK_LIMIT = 128 * 1024


def allowed_name(name):
    return (isinstance(name, str) and MODEL.fullmatch(name) is not None
            and not any(part in name.lower() for part in ("cloud", "remote", "ollama.com", "ollama.ai"))
            and not ("." in name.split("/", 1)[0] and "/" in name))


class Ollama:
    def __init__(self, url):
        self.host, self.port = local_address(url)
        self.retained = None

    @contextmanager
    def connect(self, method, path, payload, stop, timeout):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=min(timeout, 30))
        transport = None
        expired = threading.Event()

        def close_socket():
            sock = transport or connection.sock
            if sock:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        def expire():
            expired.set()
            close_socket()

        timer = threading.Timer(timeout, expire)
        timer.daemon = True
        stop.bind(close_socket)
        timer.start()
        try:
            connection.connect()
            transport = connection.sock
            stop.check()
            transport.settimeout(min(timeout, 90))
            if expired.is_set():
                raise TimeoutError
            body = encode(payload).encode() if payload is not None else None
            connection.request(method, path, body=body, headers={"Content-Type": "application/json"} if body else {})
            with connection.getresponse() as response:
                if response.status != 200:
                    code = {404: "model_missing", 429: "ollama_busy", 503: "ollama_busy", 507: "model_memory"}.get(
                        response.status, "ollama_rejected")
                    if response.status == 500:
                        excerpt = response.read(4096).lower()
                        if b"memory" in excerpt or b"allocat" in excerpt:
                            code = "model_memory"
                    raise Problem(code, "Ollama could not run the requested local model. Check setup or choose a smaller model.", 503, True)
                yield response
                stop.check()
                if expired.is_set():
                    raise TimeoutError
        except Problem:
            stop.check()
            if expired.is_set():
                raise Problem("model_timeout", "The local model stopped responding. Try again or choose a smaller model.", 503, True) from None
            raise
        except (OSError, http.client.HTTPException) as exc:
            stop.check()
            if isinstance(exc, TimeoutError) or expired.is_set():
                raise Problem("model_timeout", "The local model stopped responding. Try again or choose a smaller model.", 503, True) from None
            raise Problem("ollama_unavailable", "Start the local Ollama server, then refresh setup.", 503, True) from None
        finally:
            timer.cancel()
            stop.unbind()
            connection.close()
            if transport:
                transport.close()

    def request(self, path, payload=None, stop=None):
        stop = stop or Stop(12)
        with self.connect("GET" if payload is None else "POST", path, payload, stop, 5) as response:
            try:
                data = response.read(RESPONSE_LIMIT + 1)
                if len(data) > RESPONSE_LIMIT:
                    raise ValueError
                value = strict_json(data.decode("utf-8"))
                if type(value) is not dict:
                    raise ValueError
                return value
            except (ValueError, RecursionError):
                stop.check()
                raise Problem("ollama_protocol", "Ollama returned invalid model metadata.", 503, True) from None

    def models(self, stop=None):
        stop = stop or Stop(20)
        tags = self.request("/api/tags", stop=stop).get("models")
        if type(tags) is not list or len(tags) > 256:
            raise Problem("ollama_protocol", "Ollama returned an invalid installed-model list.", 503, True)
        return [item for item in tags if type(item) is dict and allowed_name(item.get("name"))
                and item.get("model", item["name"]) == item["name"] and type(item.get("size")) is int
                and item["size"] >= 10 * 1024 * 1024 and re.fullmatch(r"[0-9a-f]{64}", str(item.get("digest")))
                and type(item.get("details")) is dict and item["details"].get("format") == "gguf"
                and not any("remote" in key.lower() or "cloud" in key.lower() for key in item)]

    def local_model(self, name, models, stop=None):
        match = next((row for row in models if row["name"] == name), None)
        if not match:
            raise Problem("model_missing", "Choose an installed, verifiable local GGUF model in setup.", 503, True)
        show = self.request("/api/show", {"model": name}, stop)
        details, info = show.get("details"), show.get("model_info")
        capabilities, model_file = show.get("capabilities"), show.get("modelfile")
        source = ""
        if isinstance(model_file, str):
            source = next((line[5:] for line in model_file.splitlines() if line.startswith("FROM ")), "")
        if (any("remote" in key.lower() or "cloud" in key.lower() for key in show)
                or type(details) is not dict or details.get("format") != "gguf" or type(info) is not dict
                or not info.get("general.architecture") or type(capabilities) is not list
                or "completion" not in capabilities or not WEIGHT.fullmatch(re.split(r"[/\\]", source)[-1])):
            raise Problem("model_unverified", "This model lacks verifiable local completion weights.", 503, True)
        return {"name": name, "digest": match["digest"], "size": match["size"], "thinking": "thinking" in capabilities}

    def chat(self, model, messages, schema, options, stop, timeout, keep_alive=0):
        if self.retained:
            prior, until = self.retained
            if time.monotonic() < until and prior != model["name"]:
                self.local_model(prior, self.models(stop), stop)
                self.request("/api/generate", {"model": prior, "keep_alive": 0, "stream": False}, stop)
                self.retained = None
        self.retained = (model["name"], time.monotonic() + timeout + keep_alive) if keep_alive else None
        payload = {"model": model["name"], "messages": messages, "stream": True,
                   "format": schema, "keep_alive": keep_alive, "options": options}
        if model["thinking"]:
            payload["think"] = False
        parts = []
        size = wire_size = 0
        truncated = False
        with self.connect("POST", "/api/chat", payload, stop, timeout) as response:
            try:
                while True:
                    stop.check()
                    line = response.readline(CHUNK_LIMIT + 1)
                    wire_size += len(line)
                    if not line.endswith(b"\n") or len(line) > CHUNK_LIMIT or wire_size > 16 * RESPONSE_LIMIT:
                        raise ValueError
                    chunk = strict_json(line.decode("utf-8"))
                    if type(chunk) is not dict or "error" in chunk or type(chunk.get("done")) is not bool:
                        raise ValueError
                    msg = chunk.get("message", {})
                    if type(msg) is not dict or msg.get("tool_calls"):
                        raise ValueError
                    content = msg.get("content", "")
                    if not isinstance(content, str):
                        raise ValueError
                    size += len(content.encode("utf-8"))
                    if size > RESPONSE_LIMIT:
                        raise ValueError
                    parts.append(content)
                    if chunk["done"]:
                        metrics = {k: chunk[k] for k in ("prompt_eval_count", "eval_count", "total_duration", "load_duration")
                                   if type(chunk.get(k)) is int and chunk[k] >= 0}
                        truncated = chunk.get("done_reason") == "length"
                        break
            except (ValueError, RecursionError):
                stop.check()
                if not line and not parts:
                    raise Problem("ollama_unavailable", "Ollama closed the connection before responding.", 503, True) from None
                raise Problem("model_protocol", "Ollama returned an invalid or incomplete stream.", 503, True) from None
        if keep_alive:
            self.retained = (model["name"], time.monotonic() + keep_alive)
        if truncated:
            raise Problem("model_context", "The model exhausted its output budget. Simplify the task or choose a larger local context.", 503, True)
        return "".join(parts), metrics
