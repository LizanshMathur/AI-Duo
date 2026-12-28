"""Private worker protocol. It accepts only files and fixed browser operations."""
import base64
import json
import re
import sys

from .core import BODY_LIMIT, VIEWPORTS, encode, strict_json
from .policy import check
from .store import digest

ORIGIN = "https://aiduo-preview.invalid"
CSP = (
    f"default-src 'none'; script-src {ORIGIN}/app.js; style-src {ORIGIN}/styles.css; "
    f"img-src 'none'; connect-src 'none'; object-src 'none'; frame-src 'none'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'; worker-src 'none'; sandbox allow-scripts allow-same-origin"
)
PERMISSIONS = "camera=(), microphone=(), geolocation=(), clipboard-read=(), clipboard-write=(), payment=(), usb=()"
MIME = {"index.html": "text/html", "styles.css": "text/css", "app.js": "text/javascript"}
MAX_PNG = 5 * 1024 * 1024


class BlockedPreview(Exception):
    def __init__(self, findings):
        self.findings = sorted(findings)


class Page:
    def __init__(self, chromium, files, viewport):
        self.browser = chromium.launch(chromium_sandbox=True, args=[
            "--disable-background-networking", "--disable-component-update", "--disable-sync",
            "--disable-extensions", "--disable-crash-reporter", "--disable-gpu", "--no-first-run", "--host-resolver-rules=MAP * ~NOTFOUND",
            "--proxy-server=http://127.0.0.1:1", "--proxy-bypass-list=<-loopback>",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
        ], timeout=14000)
        self.viewport = viewport
        self.findings = set()
        self.denied = False
        self.popups = []
        width, height = VIEWPORTS[viewport]
        self.context = self.browser.new_context(viewport={"width": width, "height": height},
                                                has_touch=True, accept_downloads=False, service_workers="block")
        self.page = self.context.new_page()
        self.page.set_default_timeout(3000)
        self.cdp = self.context.new_cdp_session(self.page)
        self.context.on("page", self.deny_popup)
        self.context.route_web_socket("**/*", self.deny_socket)
        pages = {f"{ORIGIN}/{name}": name for name in MIME}

        def route(request_route):
            request = request_route.request
            path = pages.get(request.url)
            if (not path or request.method != "GET" or request.frame != self.page.main_frame
                    or request.is_navigation_request() != (path == "index.html")
                    or self.page.url not in ("about:blank", ORIGIN + "/index.html")):
                self.denied = True
                self.findings.add("Chromium denied a request outside the three project files.")
                request_route.abort("blockedbyclient")
                return
            request_route.fulfill(status=200, body=files[path], content_type=MIME[path] + "; charset=utf-8",
                                  headers={"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                                           "Permissions-Policy": PERMISSIONS, "Referrer-Policy": "no-referrer",
                                           "Cache-Control": "no-store", "Cross-Origin-Resource-Policy": "same-origin"})

        self.context.route("**/*", route)
        self.page.on("framenavigated", self.navigation)
        self.page.on("console", self.console)
        self.page.on("pageerror", self.page_error)
        self.page.on("filechooser", self.file_chooser)
        self.page.on("download", self.download)
        self.page.goto(ORIGIN + "/index.html", wait_until="load", timeout=5000)

    def navigation(self, navigated):
        if navigated != self.page.main_frame or navigated.url.split("#", 1)[0] != ORIGIN + "/index.html":
            self.findings.add("Chromium blocked or detected navigation outside the project page.")
            self.denied = True

    def deny_popup(self, page):
        self.denied = True
        self.findings.add("Chromium denied a popup.")
        self.popups.append(page)

    def deny_socket(self, connection):
        self.denied = True
        self.findings.add("Chromium denied a WebSocket.")

    def console(self, message):
        if message.type == "error":
            if "Content Security Policy" in message.text or "sandbox" in message.text:
                self.denied = True
                self.findings.add("Chromium denied an operation under the preview security policy.")
            else:
                self.findings.add("The page logged a Chromium console error.")

    def page_error(self, error):
        categories = {
            "TypeError": "A JavaScript operation received an unexpected value",
            "ReferenceError": "JavaScript referenced an undefined variable",
            "SyntaxError": "JavaScript contains invalid syntax",
            "SecurityError": "Chromium refused an operation under the preview policy",
            "RangeError": "A JavaScript value was outside its allowed range",
        }
        message = categories.get(error.name, "JavaScript raised an uncaught page error")
        match = re.search(r"aiduo-preview\.invalid/app\.js:(\d{1,6}):(\d{1,6})", error.stack or "")
        if match:
            message += f" at app.js:{match[1]}:{match[2]}"
        if error.name == "TypeError" and "null" in error.message:
            message += ". Check that the referenced element exists and its selector matches the HTML"
        self.findings.add(message + ".")

    def download(self, _):
        self.denied = True
        self.findings.add("Chromium denied a download.")

    def file_chooser(self, _):
        self.denied = True
        self.findings.add("Chromium denied a file chooser.")

    def ensure_safe(self):
        if self.denied:
            for popup in self.popups:
                if not popup.is_closed():
                    popup.close()
            raise BlockedPreview(self.findings)

    def measure(self):
        return self.page.evaluate("""() => ({
          visible: Boolean(document.body && document.body.innerText.trim() &&
            document.body.getBoundingClientRect().height && getComputedStyle(document.body).visibility === 'visible' &&
            getComputedStyle(document.body).opacity !== '0'),
          overflow: Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0) - innerWidth
        })""")

    def png(self):
        self.ensure_safe()
        result = self.cdp.send("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        png = base64.b64decode(result["data"], validate=True)
        self.ensure_safe()
        if len(png) > MAX_PNG:
            raise OverflowError
        return png

    def resize(self, viewport):
        self.viewport = viewport
        width, height = VIEWPORTS[viewport]
        self.page.set_viewport_size({"width": width, "height": height})

    def action(self, request):
        op = request["action"]
        if op == "click":
            self.page.mouse.click(request["x"], request["y"])
        elif op == "tap":
            self.page.touchscreen.tap(request["x"], request["y"])
        elif op == "scroll":
            self.page.mouse.wheel(request["dx"], request["dy"])
            self.page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        elif op == "type":
            self.page.keyboard.insert_text(request["text"])
        elif op == "key":
            self.page.keyboard.press(request["key"])
        elif op == "resize":
            self.resize(request["viewport"])
        elif op == "refresh":
            self.findings.clear()
            self.page.reload(wait_until="load", timeout=5000)
            self.page.evaluate("() => window.scrollTo({top: 0, left: 0, behavior: 'instant'})")
        elif op != "frame":
            raise ValueError
        return {"png": base64.b64encode(self.png()).decode("ascii"), "viewport": self.viewport,
                "checks": sorted(self.findings)}


def main():
    from playwright.sync_api import Error, TimeoutError, sync_playwright

    preview = None
    stage = "launch"
    try:
        with sync_playwright() as playwright:
            while line := sys.stdin.buffer.readline(BODY_LIMIT + 1):
                req = strict_json(line)
                if req["action"] == "benchmark":
                    from .benchmark import verify
                    stage = "render"
                    print(encode({"results": verify(playwright.chromium, req["files"], req["case"])}), flush=True)
                    return
                if req["action"] in {"validate", "open"}:
                    preview = Page(playwright.chromium, req["files"], req.get("viewport", "desktop"))
                    stage = "render"
                if req["action"] == "validate":
                    report = []
                    checks = []
                    for viewport, (width, height) in VIEWPORTS.items():
                        preview.resize(viewport)
                        if viewport != "desktop":
                            preview.page.reload(wait_until="load", timeout=5000)
                        measured = preview.measure()
                        if not measured["visible"]:
                            checks.append(check("failed", f"No visible body text at {width}×{height}."))
                        if measured["overflow"] > 3:
                            checks.append(check("failed", f"Horizontal overflow of {measured['overflow']} px at {width}×{height}."))
                        try:
                            screenshot = preview.png()
                        except BlockedPreview as denied:
                            checks.extend(check("failed", message) for message in denied.findings)
                            print(encode({"checks": checks, "viewports": report,
                                          "chromium": preview.browser.version}), flush=True)
                            return
                        report.append(dict(measured, viewport=viewport, width=width, height=height,
                                           screenshot_sha256=digest(screenshot)))
                    checks.extend(check("failed", message) for message in sorted(preview.findings))
                    if not checks:
                        checks.append(check("passed", "Chromium rendered both viewports without detected overflow or runtime errors."))
                    reply = {"checks": checks, "viewports": report, "chromium": preview.browser.version}
                else:
                    try:
                        reply = preview.action({"action": "frame"} if req["action"] == "open" else req)
                    except BlockedPreview as denied:
                        print(encode({"error": "preview_blocked", "findings": denied.findings}), flush=True)
                        return
                print(encode(reply), flush=True)
                if req["action"] == "validate":
                    preview.browser.close()
                    return
            if preview is not None:
                preview.browser.close()
    except BlockedPreview as denied:
        print(encode({"error": "preview_blocked", "findings": denied.findings}), flush=True)
    except TimeoutError:
        print(json.dumps({"error": "browser_timeout"}), flush=True)
    except OverflowError:
        print(json.dumps({"error": "frame_size"}), flush=True)
    except Error:
        print(json.dumps({"error": "browser_unavailable" if stage == "launch" else "browser_failure"}), flush=True)


if __name__ == "__main__":
    main()
