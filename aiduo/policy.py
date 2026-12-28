"""Static source checks. Browser containment is a separate enforcement layer."""
import re
from html.parser import HTMLParser

from .core import FILES

BLOCK_TAGS = {"base", "iframe", "frame", "frameset", "object", "embed", "applet",
              "style", "portal", "img", "picture", "audio", "video", "source", "track",
              "svg", "math", "noscript", "template"}
URI_ATTRS = {"href", "src", "srcset", "action", "formaction", "data", "background",
             "poster", "ping", "cite", "longdesc", "manifest", "xlink:href", "srcdoc",
             "attributionsrc", "itemid", "itemtype", "itemprop"}
ANCHOR = re.compile(r"#[A-Za-z0-9_.:-]*")
ATTRIBUTE = re.compile(r"[a-z_][a-z0-9_.:-]*")
NETWORK = re.compile(r"(?:\b(?:https?|wss?|file|ftp|blob|data|javascript)\s*:|['\"(=]\s*//)", re.I)
CSS_NETWORK = re.compile(r"\burl\s*\(|@\s*import|image-set\s*\(|\\", re.I)
JS_NETWORK = re.compile(r"\b(?:fetch|XMLHttpRequest|WebSocket|WebTransport|EventSource|sendBeacon|Worker|"
                        r"SharedWorker|serviceWorker|RTCPeerConnection|eval|importScripts|localStorage|indexedDB|"
                        r"showOpenFilePicker|showSaveFilePicker|showDirectoryPicker)\b|\bimport\s*\(", re.I)


def check(status, message, path=None):
    out = {"status": status, "message": message}
    if path:
        out["path"] = path
    return out


class SiteHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.report = []
        self.lang = self.viewport = self.title = self.title_open = self.script = self.style = 0
        self.script_open = False
        self.labels = set()
        self.inputs = []

    def fail(self, message):
        self.report.append(check("failed", message, "index.html"))

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if len(attrs) != len(pairs):
            self.fail("Remove duplicate HTML attributes.")
        if any(not ATTRIBUTE.fullmatch(name) for name in attrs):
            line, _ = self.getpos()
            self.fail(f"Correct malformed HTML attributes on line {line}. Use quoted values after an equals sign.")
        if tag in BLOCK_TAGS:
            self.fail(f"The <{tag}> element is outside the local static file contract.")
        if tag == "html":
            self.lang += bool(re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", attrs.get("lang") or ""))
        if tag == "title":
            self.title_open += 1
        if tag == "meta":
            if "http-equiv" in attrs:
                self.fail("Remove meta HTTP directives.")
            if (attrs.get("name") or "").lower() == "viewport":
                value = re.sub(r"\s+", "", (attrs.get("content") or "").lower())
                self.viewport += "width=device-width" in value.split(",")
                if "user-scalable=no" in value or "maximum-scale=1" in value:
                    self.report.append(check("warn", "Allow visitors to zoom the page.", "index.html"))
        if tag == "script":
            self.script += attrs.get("src") == "app.js"
            self.script_open = True
            if set(attrs) - {"src", "defer", "type"} or attrs.get("src") != "app.js" or attrs.get("type") not in (None, "module", "text/javascript"):
                self.fail("Load JavaScript through app.js only.")
        if tag == "link":
            self.style += attrs.get("rel") == "stylesheet" and attrs.get("href") == "styles.css"
            if set(attrs) - {"href", "rel", "media"} or attrs.get("rel") != "stylesheet" or attrs.get("href") != "styles.css":
                self.fail("Load CSS through styles.css only.")
        if tag == "label" and attrs.get("for"):
            self.labels.add(attrs["for"])
        if tag in {"input", "select", "textarea"} and (attrs.get("type") or "").lower() != "hidden":
            self.inputs.append(attrs)
        if tag == "input" and (attrs.get("type") or "").lower() in {"password", "file"}:
            self.fail("Credential and file inputs are outside the local website scope.")
        for name, value in pairs:
            if name.startswith("on") or name in {"style", "target", "download", "nonce", "autofocus"}:
                self.fail("Remove inline handlers, inline styles, navigation targets and download attributes.")
            if name in URI_ATTRS:
                valid = ((tag == "a" and name == "href" and ANCHOR.fullmatch(value or ""))
                         or (tag, name, value) in {("script", "src", "app.js"), ("link", "href", "styles.css")})
                if not valid:
                    self.fail("Use only page anchors and the two local source references.")

    def handle_endtag(self, tag):
        if tag == "script":
            self.script_open = False
        if tag == "title":
            self.title_open = max(0, self.title_open - 1)

    def handle_data(self, data):
        if self.script_open and data.strip():
            self.fail("Move inline JavaScript into app.js.")
        if self.title_open and data.strip():
            self.title += 1


def static_checks(files):
    parser = SiteHTML()
    try:
        parser.feed(files["index.html"])
        parser.close()
    except (ValueError, AssertionError):
        return [check("failed", "HTML could not be parsed.", "index.html")]
    for value, name in ((parser.lang, "language"), (parser.viewport, "responsive viewport"),
                        (parser.title, "non-empty title")):
        if value == 0:
            parser.fail(f"Provide a {name}.")
    for path, refs in (("app.js", parser.script), ("styles.css", parser.style)):
        if refs > 1 or (files[path].strip() and refs != 1):
            parser.fail(f"Reference {path} once when it contains source.")
    if parser.script_open or parser.title_open:
        parser.fail("Close the script and title elements.")
    if any(not (input_.get("aria-label") or input_.get("aria-labelledby") or input_.get("id") in parser.labels)
           for input_ in parser.inputs):
        parser.report.append(check("warn", "Check input labels with a keyboard and screen reader.", "index.html"))
    for name, pattern in (("styles.css", CSS_NETWORK), ("app.js", JS_NETWORK)):
        if NETWORK.search(files[name]) or pattern.search(files[name]):
            parser.report.append(check("failed", "Remove network, dynamic code, or unsupported resource APIs.", name))
    report = list({(item["status"], item["message"], item.get("path")): item for item in parser.report}.values())
    if not any(item["status"] == "failed" for item in report):
        report.insert(0, check("passed", f"Source policy checked all {len(FILES)} local files."))
    return report
