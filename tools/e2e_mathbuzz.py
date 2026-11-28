#!/usr/bin/env python3
"""End-to-end smoke test for MathBuzz (headless Chromium via Playwright).

Assumes the app is already running at BASE_URL (default http://localhost:8790/).
Run with:  .venv/bin/python tools/e2e_mathbuzz.py

Steps: diagnostic -> path -> lesson (study mode + slider) -> test with hint.
Prints PASS/FAIL per step and exits nonzero on the first failure.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

from playwright.sync_api import Locator, Page, TimeoutError as PWTimeout, sync_playwright

BASE_URL = os.environ.get("MATHBUZZ_URL", "http://localhost:8790/")
ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
TIMEOUT = 15_000
MAX_DIAG_ROUNDS = 16

INPUT_SEL = 'input[placeholder="Your answer"]'


class StepFailed(Exception):
    pass


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise StepFailed(msg)


def visible_input(page: Page) -> Locator:
    return page.locator(INPUT_SEL).first


def run_step(name: str, fn) -> None:
    try:
        result = fn()
    except Exception as exc:  # noqa: BLE001 - report any failure of the step
        print(f"FAIL {name}: {exc}")
        raise SystemExit(1)
    suffix = f" - {result}" if result else ""
    print(f"PASS {name}{suffix}")


def step_diagnostic(page: Page, state: dict) -> str:
    page.goto(BASE_URL, wait_until="domcontentloaded")
    page.get_by_role("button", name=re.compile("I don't know where to start")).click()
    # the diagnostic route loads its first question asynchronously
    page.wait_for_selector('input[placeholder="Your answer"]', timeout=TIMEOUT)

    answered = 0
    for _ in range(MAX_DIAG_ROUNDS):
        inp = visible_input(page)
        if inp.count() == 0 or not inp.is_visible():
            break
        inp.fill("1")
        inp.press("Enter")
        answered += 1
        # Wait for the diagnostic to advance (input cleared and enabled) or for the path page.
        page.wait_for_function(
            """(sel) => {
                const i = document.querySelector(sel);
                if (!i) return true;
                return i.value === '' && !i.disabled;
            }""",
            arg=INPUT_SEL,
            timeout=TIMEOUT,
        )
        if page.get_by_role("heading", name="Your path").count() > 0:
            break

    check(1 <= answered <= 15, f"answered {answered} questions, expected 1..15")
    page.wait_for_selector("text=Your path", timeout=TIMEOUT)
    state["answered"] = answered
    return f"{answered} questions answered"


def step_path(page: Page, state: dict) -> str:
    check(page.get_by_role("heading", name="Your path").is_visible(), "heading 'Your path' not visible")
    numbered = page.locator("li.mb-step .mb-num")
    count = numbered.count()
    check(count >= 5, f"found {count} numbered skills, expected >= 5")
    start = page.get_by_role("button", name="Start", exact=True)
    check(start.count() >= 1, "no 'Start' button on path page")
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / "path.png"), full_page=True)
    start.first.click()
    page.wait_for_url(re.compile(r"/learn/"), timeout=TIMEOUT)
    return f"{count} numbered skills, screenshot saved"


def step_lesson(page: Page, state: dict) -> str:
    check("/learn/" in page.url, f"not on a lesson page: {page.url}")
    page.wait_for_selector(".mb-lesson", timeout=TIMEOUT)

    dialog_heading = page.get_by_role("heading", name="Ready to study?")
    if dialog_heading.count() > 0 and dialog_heading.first.is_visible():
        silence = page.get_by_label("Silence notifications")
        fullscreen = page.get_by_label("Full screen")
        if silence.is_checked():
            silence.uncheck()
        if fullscreen.is_checked():
            fullscreen.uncheck()
        dlg_start = page.locator('[role="dialog"]').get_by_role("button", name="Start", exact=True)
        dlg_start.click()

    pill = page.locator(".st-pill")
    pill.wait_for(state="visible", timeout=TIMEOUT)
    check(re.search(r"\d+:\d\d", pill.inner_text()) is not None,
          f"timer pill has no m:ss clock: {pill.inner_text()!r}")
    timer_text = pill.inner_text().strip()

    slider = page.locator('input[type="range"]').first
    check(slider.count() > 0, "no input[type=range] on lesson page")
    before = page.locator(".mb-lesson").inner_text()
    slider.focus()
    slider.press("ArrowRight")
    after = page.locator(".mb-lesson").inner_text()
    if after == before:
        slider.press("ArrowLeft")
        slider.press("ArrowLeft")
        after = page.locator(".mb-lesson").inner_text()
    check(after != before, "lesson content did not change after moving the slider")

    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / "lesson.png"), full_page=True)
    return f"timer {timer_text}, slider moved, screenshot saved"


def step_test_and_hint(page: Page, state: dict) -> str:
    page.get_by_role("button", name="Start the test", exact=True).click()
    inp = page.locator(INPUT_SEL).first
    inp.wait_for(state="visible", timeout=TIMEOUT)
    inp.fill("999")
    inp.press("Enter")

    feedback = page.locator(".mb-fbcard")
    page.wait_for_function(
        "() => { const f = document.querySelector('.mb-fbcard'); return f && f.textContent.includes('Not quite'); }",
        timeout=TIMEOUT,
    )
    check("Not quite" in feedback.inner_text(), f"feedback was {feedback.inner_text()!r}")

    page.locator(".mb-quizacts").get_by_role("button", name="Hint", exact=True).click()
    hint = page.locator(".mb-fbsec p")
    try:
        hint.first.wait_for(state="visible", timeout=30_000)
    except PWTimeout as exc:
        raise StepFailed("no hint paragraph appeared within 30 s") from exc
    hint_text = hint.first.inner_text().strip()
    check(bool(hint_text), "hint paragraph is empty")
    print(f"  hint: {hint_text}")
    return "hint received"


def _check_shots() -> str:
    for name in ("path.png", "lesson.png"):
        f = SHOTS / name
        check(f.exists() and f.stat().st_size > 0, f"missing screenshot {f}")
    return f"{SHOTS / 'path.png'}, {SHOTS / 'lesson.png'}"


def main() -> int:
    state: dict = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.set_default_timeout(TIMEOUT)
        try:
            run_step("1-2 diagnostic loop", lambda: step_diagnostic(page, state))
            run_step("3 path page", lambda: step_path(page, state))
            run_step("4 lesson page + study mode + slider", lambda: step_lesson(page, state))
            run_step("5 test, wrong answer, hint", lambda: step_test_and_hint(page, state))
            run_step("6 screenshots saved", lambda: _check_shots())
        finally:
            browser.close()
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
