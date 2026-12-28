#!/usr/bin/env python3
"""End-to-end workspace and sandbox regression tests using pinned Chromium."""
import io
import os
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiduo.browser import Worker, browser_available, validate
from aiduo.core import Problem, Stop, file_list
from tests.fixture import Client, SITE, fixture, workspace_http


class BrowserTests(unittest.TestCase):
    def test_browser_worker_site_and_runtime_failure(self):
        report = validate(SITE, Stop(35))
        self.assertEqual(report["status"], "passed", report)
        self.assertEqual([item["width"] for item in report["viewports"]], [1280, 390])
        self.assertTrue(all(len(item["screenshot_sha256"]) == 64 for item in report["viewports"]))
        broken = dict(SITE, **{"app.js": "throw new Error('Fixture failure')"})
        errors = validate(broken, Stop(35))
        self.assertEqual(errors["status"], "failed")
        self.assertTrue(any("page error" in row["message"] for row in errors["checks"]))
        missing = dict(SITE, **{"index.html": SITE["index.html"].replace("styles.css", "missing.css")})
        self.assertEqual(validate(missing, Stop(35))["status"], "failed")
        wide = dict(SITE, **{"styles.css": SITE["styles.css"] + "main{width:1400px}"})
        self.assertTrue(any("overflow" in c["message"] for c in validate(wide, Stop(35))["checks"]))

    def test_worker_denies_unapproved_browser_capabilities(self):
        source = dict(SITE, **{"app.js": """
async function checkContainment() {
  try { await fetch('https://resource.invalid/fixture'); } catch {}
  try { await fetch('http://127.0.0.1:1/health'); } catch {}
  try { await fetch('file:///aiduo-test-nonexistent'); } catch {}
  try { new WebSocket('wss://resource.invalid/fixture'); } catch {}
  window.open('about:blank');
  const download = document.createElement('a');
  download.href = 'data:text/plain,fixture';
  download.download = 'fixture.txt';
  document.body.append(download);
  download.click();
}
checkContainment();
"""})
        worker = Worker()
        try:
            with self.assertRaises(Problem) as denied:
                worker.call({"action": "open", "files": source, "viewport": "desktop"}, Stop(25), 24)
            self.assertEqual(denied.exception.code, "preview_blocked")
            self.assertIn("denied", str(denied.exception))
        finally:
            worker.close()

    def test_worker_interaction_and_loop_timeout(self):
        worker = Worker()
        try:
            opening = worker.call({"action": "open", "files": SITE, "viewport": "desktop"}, Stop(25), 24)
            changed = worker.call({"action": "key", "key": "Tab"}, Stop(8), 7)
            dark = worker.call({"action": "key", "key": "Enter"}, Stop(8), 7)
            self.assertNotEqual(opening["png"], changed["png"])
            self.assertNotEqual(changed["png"], dark["png"])
            worker.call({"action": "key", "key": "Tab"}, Stop(8), 7)
            typed = worker.call({"action": "type", "text": "Local visitor"}, Stop(8), 7)
            self.assertNotEqual(dark["png"], typed["png"])
            scrolled = worker.call({"action": "scroll", "dx": 0, "dy": 1000}, Stop(8), 7)
            self.assertNotEqual(typed["png"], scrolled["png"])
            shrunk = worker.call({"action": "resize", "viewport": "mobile"}, Stop(8), 7)
            self.assertEqual(shrunk["viewport"], "mobile")
        finally:
            worker.close()
        looping = dict(SITE, **{"app.js": "document.querySelector('button').onclick = () => { while (true) {} };"})
        worker = Worker()
        try:
            worker.call({"action": "open", "files": looping, "viewport": "desktop"}, Stop(20), 19)
            worker.call({"action": "key", "key": "Tab"}, Stop(8), 7)
            with self.assertRaises(Problem) as result:
                worker.call({"action": "key", "key": "Enter"}, Stop(4.5), 4)
            self.assertIn(result.exception.code, ("browser_timeout", "browser_failure"))
        finally:
            worker.close()
        self.assertIsNotNone(worker.proc.poll())

    def test_web_journey(self):
        from playwright.sync_api import expect, sync_playwright

        with fixture() as (_, url), tempfile.TemporaryDirectory(prefix="aiduo-ui-") as data, sync_playwright() as p:
            browser = p.chromium.launch(chromium_sandbox=True)
            context = browser.new_context(viewport={"width": 1440, "height": 920}, accept_downloads=True)
            page = context.new_page()
            page.set_default_timeout(12000)
            errors, observed_origins, expected_origins = [], set(), set()
            from urllib.parse import urlsplit

            def track(request):
                url = urlsplit(request.url)
                if url.scheme in {"http", "https"}:
                    observed_origins.add(f"{url.scheme}://{url.netloc}")

            context.on("request", track)
            page.on("pageerror", lambda error: errors.append(str(error)))
            with workspace_http(url, data) as (work, server):
                expected_origins.add(server.origin)
                page.goto(server.origin)
                self.pair(page, work.sessions.code)
                page.get_by_role("button", name="Settings", exact=True).click()
                expect(page.get_by_role("dialog")).to_contain_text("Chromium installed")
                page.locator('select[name="theme"]').select_option("dark")
                page.get_by_role("button", name="Save settings", exact=True).click()
                expect(page.locator("html")).to_have_attribute("data-theme", "dark")

                page.get_by_label("Project name").fill("Studio project")
                page.get_by_role("button", name="Create project").click()
                expect(page.get_by_role("heading", name="Studio project")).to_be_visible()
                page.get_by_label("What should your website do?").fill("Build a portfolio with a theme toggle")
                page.get_by_role("button", name="Suggest skills").click()
                page.get_by_role("button", name="Review Frontend Design").click()
                page.get_by_role("button", name="Install skill").click()
                page.get_by_role("button", name="Use in this run").click()
                page.get_by_role("button", name="Close dialog").click()
                expect(page.locator("#selected-skills")).to_have_text("Frontend Design")

                page.get_by_role("button", name="Skills", exact=True).click()
                page.get_by_role("button", name="Import Markdown").click()
                markdown = (Path(__file__).resolve().parents[1] / "skills/website-builder/SKILL.md").read_text()
                markdown = markdown.replace("id: website-builder", "id: ui-fixture").replace("name: Website Builder", "name: UI Fixture")
                page.get_by_label("Markdown skill file").set_input_files(
                    {"name": "SKILL.md", "mimeType": "text/markdown", "buffer": markdown.encode()})
                page.get_by_role("button", name="Review Markdown").click()
                page.get_by_role("button", name="Install reviewed skill").click()
                page.get_by_role("button", name="Disable skill").click()
                expect(page.get_by_role("dialog")).to_contain_text("Disabled")
                page.get_by_role("button", name="Remove imported skill").click()
                page.get_by_role("button", name="Confirm removal").click()
                expect(page.get_by_role("heading", name="UI Fixture")).to_have_count(0)
                page.get_by_role("button", name="Close dialog").click()

                for mode in ("Fast", "Balanced", "Deep"):
                    try:
                        page.get_by_label("Reasoning mode").select_option(mode, timeout=25000)
                    except Exception as error:
                        self.fail(f"{mode} selector blocked: {page.locator('#run-status').text_content()}, "
                                  f"{page.locator('#error').text_content()}. {error}")
                    page.locator("#build").click()
                    expect(page.locator("#run-status")).to_contain_text("Succeeded", timeout=65000)
                    try:
                        expect(page.locator("#preview-frame")).to_be_visible(timeout=27000)
                    except AssertionError as error:
                        self.fail(f"{mode} preview failed: {page.locator('#error').text_content()}, "
                                  f"{page.locator('#preview-empty').text_content()}. {error}")
                expect(page.locator("iframe")).to_have_count(0)
                expect(page.get_by_role("heading", name="Workshop", exact=True)).to_have_count(0)
                page.get_by_label("Page key").select_option("Tab")
                page.get_by_role("button", name="Send key").click()
                expect(page.locator("#preview-feedback")).to_contain_text("Preview ready")
                page.get_by_label("Page key").select_option("Enter")
                before = page.locator("#preview-frame").get_attribute("src")
                page.get_by_role("button", name="Send key").click()
                expect(page.locator("#preview-frame")).not_to_have_attribute("src", before)
                page.get_by_label("Size").select_option("mobile")
                expect(page.locator("#preview-feedback")).to_contain_text("Preview ready")
                page.get_by_role("button", name="Scroll down").click()
                expect(page.locator("#preview-feedback")).to_contain_text("Preview ready")
                page.get_by_role("button", name="Refresh", exact=True).click()
                expect(page.locator("#preview-feedback")).to_contain_text("Preview ready")
                page.locator("#timeline summary").click()
                page.set_viewport_size({"width": 390, "height": 844})
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 391)
                artifacts = os.environ.get("AIDUO_SCREENSHOTS")
                if artifacts:
                    folder = Path(artifacts)
                    folder.mkdir(parents=True, exist_ok=True)
                    page.screenshot(path=folder / "workspace-mobile.png", full_page=True)
                    page.set_viewport_size({"width": 1440, "height": 920})
                    page.get_by_label("Size").select_option("desktop")
                    expect(page.locator("#preview-feedback")).to_contain_text("Preview ready")
                    page.screenshot(path=folder / "workspace-desktop.png", full_page=True)
                else:
                    page.set_viewport_size({"width": 1440, "height": 920})

                page.get_by_role("button", name="Files", exact=True).click()
                editor = page.get_by_label("Source editor")
                initial = editor.input_value()
                editor.fill(initial.replace("Workshop", "Local workshop"))
                page.get_by_role("button", name="Compare", exact=True).click()
                expect(page.get_by_role("dialog")).to_contain_text("Local workshop")
                page.get_by_role("button", name="Close dialog").click()
                page.reload()
                expect(page.get_by_role("heading", name="Studio project")).to_be_visible()
                page.get_by_role("button", name="Files", exact=True).click()
                expect(editor).to_have_value(initial.replace("Workshop", "Local workshop"))
                page.get_by_role("button", name="Save files").click()
                expect(page.locator("#run-status")).to_contain_text("Succeeded", timeout=35000)
                expect(page.locator("#editor-status")).to_have_text("No unsaved changes.")
                page.get_by_role("button", name="History", exact=True).click()
                page.get_by_role("button", name="Restore", exact=True).first.click()
                page.get_by_role("button", name="Restore revision", exact=True).click()
                expect(page.locator("#run-status")).to_contain_text("Succeeded", timeout=35000)
                expect(editor).to_have_value(initial, timeout=35000)

                page.get_by_label("What should your website do?").fill("fixture:slow-build")
                page.get_by_label("Reasoning mode").select_option("Fast")
                page.locator("#build").click()
                expect(page.locator("#events")).to_contain_text("Build with", timeout=10000)
                page.get_by_role("button", name="Stop", exact=True).click()
                expect(page.locator("#run-status")).to_contain_text("Cancelled", timeout=10000)
                expect(page.get_by_role("button", name="Retry", exact=True)).to_be_visible()
                page.get_by_role("button", name="Rename", exact=True).click()
                page.get_by_label("New project name").fill("Reopened studio")
                page.get_by_role("button", name="Save name").click()
                with page.expect_download() as archive_event:
                    page.get_by_role("link", name="Download ZIP").click()
                archive = archive_event.value.path().read_bytes()
                with zipfile.ZipFile(io.BytesIO(archive)) as exported:
                    self.assertEqual(exported.namelist(), list(SITE))
                    with tempfile.TemporaryDirectory(prefix="aiduo-export-") as target:
                        exported.extractall(target)
                        playback = context.new_page()
                        playback.goto((Path(target) / "index.html").as_uri())
                        playback.get_by_role("button", name="Toggle theme").click()
                        expect(playback.locator("#state")).to_have_text("Dark theme")
                        playback.close()
            with workspace_http(url, data) as (work, server):
                expected_origins.add(server.origin)
                page.goto(server.origin)
                self.pair(page, work.sessions.code)
                expect(page.get_by_role("heading", name="Reopened studio")).to_be_visible()
                expect(page.get_by_role("link", name="Download ZIP")).to_be_visible()
                page.get_by_role("button", name="Projects", exact=True).click()
                page.get_by_role("searchbox", name="Search projects").fill("reopen")
                page.get_by_role("button", name="Reopened studio").click()
                page.get_by_role("button", name="Delete project", exact=True).click()
                page.get_by_role("dialog").get_by_role("button", name="Delete project", exact=True).click()
                expect(page.get_by_role("heading", name="Projects", exact=True)).to_be_visible()
                expect(page.get_by_role("button", name="Reopened studio")).to_have_count(0)
                self.assertFalse(errors, errors)
                self.assertEqual(observed_origins, expected_origins)
            browser.close()

    @staticmethod
    def pair(page, code):
        page.get_by_label("Pairing code").fill(code)
        page.get_by_role("button", name="Pair and continue").click()
        page.get_by_role("button", name="Projects", exact=True).wait_for()

    def test_setup_missing_model_and_conflicting_editor(self):
        from playwright.sync_api import expect, sync_playwright

        with fixture() as (_, url), workspace_http(url) as (work, server), sync_playwright() as p:
            browser = p.chromium.launch(chromium_sandbox=True)
            context = browser.new_context(viewport={"width": 390, "height": 844})
            page = context.new_page()
            tape = {"models": [], "ollama": False, "ollama_version": None, "browser": True, "warnings": ["Start Ollama."],
                    "free_bytes": 2 ** 36, "data_bytes": 0, "data_dir": "test fixture", "python": "fixture",
                    "commands": ["ollama serve"]}
            page.route("**/api/v1/setup", lambda route: route.fulfill(json=tape))
            page.goto(server.origin)
            self.pair(page, work.sessions.code)
            expect(page.get_by_role("dialog")).to_contain_text("ollama serve")
            page.get_by_role("button", name="Close dialog").focus()
            page.keyboard.press("Enter")
            expect(page.get_by_role("dialog")).to_have_count(0)
            page.unroute("**/api/v1/setup")
            client = Client(server.server_port)
            work.sessions.code = "another-fixture-code"
            client.pair(work.sessions.code)
            project = client.take("/projects", "POST", {"title": "Conflict fixture"})["id"]
            entry = client.wait(client.take(f"/projects/{project}/manual-save", "POST", {
                "base_revision": None, "files": file_list(SITE)})["job_id"])
            self.assertEqual(entry["status"], "succeeded", entry)
            page.get_by_role("button", name="Projects", exact=True).click()
            page.get_by_role("button", name="Conflict fixture").click()
            page.get_by_role("button", name="Files", exact=True).click()
            page.get_by_label("Source editor").fill(SITE["index.html"].replace("Workshop", "Unsaved studio"))
            base = entry["revision_id"]
            updated = dict(SITE, **{"index.html": SITE["index.html"].replace("Workshop", "Other saved edit")})
            result = client.wait(client.take(f"/projects/{project}/manual-save", "POST",
                                             {"base_revision": base, "files": file_list(updated)})["job_id"])
            self.assertEqual(result["status"], "succeeded", result)
            page.get_by_role("button", name="Save files").click()
            expect(page.get_by_role("alert")).to_contain_text("saved revision changed")
            expect(page.get_by_label("Source editor")).to_have_value(re.compile("Unsaved studio"))
            browser.close()


if __name__ == "__main__":
    if not browser_available():
        sys.exit("BLOCKED: run python -m playwright install chromium")
    unittest.main(verbosity=2)
