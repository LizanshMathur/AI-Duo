"""Fixed selectors for the local acceptance benchmark, hosted only in the worker."""
from .worker import Page


def verify(chromium, files, case):
    preview = Page(chromium, files, "desktop")
    page = preview.page
    results = []

    def result(label, okay):
        results.append({"check": label, "passed": bool(okay)})

    def click(selector):
        page.locator(selector).click(timeout=1800)

    def text(selector):
        node = page.locator(selector)
        return node.evaluate(
            "element => ('value' in element ? element.value : element.innerText).trim()", timeout=1800
        )

    try:
        if case in {"B01", "B05"}:
            for name in ("bio", "projects", "contact"):
                result(name + " visible", page.locator("#" + name).is_visible())
            before = page.locator("body").evaluate("node => getComputedStyle(node).backgroundColor")
            toggle = page.locator("#theme")
            pressed = toggle.get_attribute("aria-pressed", timeout=1800)
            click("#theme")
            result("Theme changes state", pressed != toggle.get_attribute("aria-pressed") or
                   before != page.locator("body").evaluate("node => getComputedStyle(node).backgroundColor"))
            if case == "B05":
                result("Page title and heading updated", page.title() == "Asha's Studio" and "Asha's Studio" in text("h1"))
        elif case == "B02":
            visible = page.locator(".event:visible")
            before = visible.count()
            click("#dance")
            result("Dance filter changes the visible schedule", 0 < visible.count() < before and
                   all(value == "dance" for value in visible.evaluate_all("rows => rows.map(row => row.dataset.category)")))
            click("#all")
            result("All restores the schedule", visible.count() == before)
        elif case == "B03":
            operations = [(2, "add", 3, "5"), (9, "divide", 3, "3"), (8, "subtract", 3, "5"),
                          (4, "multiply", 2, "8")]
            for left, operation, right, expected in operations:
                click("#clear")
                for selector in (f"#digit-{left}", "#" + operation, f"#digit-{right}", "#equals"):
                    click(selector)
                result(f"{left} {operation} {right} = {expected}", text("#display") == expected)
            click("#clear")
            result("Clear resets display", text("#display") in {"", "0"})
            for selector in ("#digit-9", "#divide", "#digit-0", "#equals"):
                click(selector)
            result("Zero division produces a bounded error", text("#display").lower() not in {"", "infinity", "nan", "9", "0"})
        elif case == "B04":
            question = text("#question")
            answer = page.locator("#answer")
            before = answer.is_visible() and bool(text("#answer"))
            reveal = page.locator("#reveal")
            reveal.focus(timeout=1800)
            page.keyboard.press("Enter")
            result("Keyboard reveals an initially hidden answer", not before and answer.is_visible() and bool(text("#answer")))
            click("#next")
            result("Next changes the question", text("#question") != question)
    except Exception:
        result("Required semantic selector or interaction failed", False)
    finally:
        result("No detected runtime errors during interactions", not preview.findings)
        preview.browser.close()
    return results
