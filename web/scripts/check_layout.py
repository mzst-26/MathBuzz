#layout regression check: open the layout check page and the unit preview at 1280 and 400 px in several themes,
#measure overlaps and overflow in the browser and save one screenshot per figure
import json
import os
import socket
import subprocess
import sys
import time
from playwright.sync_api import sync_playwright

webDir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
widths = [1280, 400]
variants = [["light", ""], ["dark", ""], ["light", "hc-dark"], ["light", "large"]]

#the checks that run inside the page (they return a list of findings)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_layout_page.js"), encoding="utf-8") as handle:
    checkScript = handle.read()

#step every scene to its last beat (the sweep found a badge that only broke on the last frame)
def stepScenes(page):
    scenes = page.locator(".vscene")
    for i in range(scenes.count()):
        nxt = scenes.nth(i).locator("button[aria-label='Next beat']")
        for step in range(12):
            if nxt.count() == 0 or nxt.first.is_disabled():
                break
            nxt.first.click()
            page.wait_for_timeout(60)
    page.wait_for_timeout(700)


#a free port for the dev server
def freePort():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def startServer(port):
    cmd = ["npx", "vite", "--port", str(port), "--strictPort", "--host", "127.0.0.1"]
    proc = subprocess.Popen(cmd, cwd=webDir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for i in range(120):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return proc
        except OSError:
            time.sleep(0.5)
    proc.kill()
    print("The dev server did not start")
    return None


#check one page at one width and variant, save the figure screenshots, return the findings
def checkPage(browser, url, tag, width, shotDir):
    page = browser.new_page(viewport={"width": width, "height": 900})
    errors = []

    #playwright calls this for every uncaught error in the page
    def onError(error):
        errors.append(str(error)[:200])

    page.on("pageerror", onError)
    page.goto(url, wait_until="networkidle", timeout=90000)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1200)
    stepScenes(page)
    found = page.evaluate(checkScript)
    for e in errors:
        found.append({"check": "page error", "error": e})
    if shotDir:
        items = page.locator("[data-check]")
        for i in range(items.count()):
            item = items.nth(i)
            name = item.get_attribute("data-check").replace("@", "-w")
            item.scroll_into_view_if_needed()
            item.screenshot(path=os.path.join(shotDir, f"{tag}-{width}-{name}.png"))
    page.close()
    return found


def main():
    shotDir = ""
    if "--shots" in sys.argv:
        shotDir = sys.argv[sys.argv.index("--shots") + 1]
        os.makedirs(shotDir, exist_ok=True)
    port = freePort()
    server = startServer(port)
    if server is None:
        return 2
    base = f"http://127.0.0.1:{port}"
    report = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for theme, preset in variants:
                query = f"?theme={theme}"
                if preset:
                    query += f"&preset={preset}"
                tag = preset or theme
                for width in widths:
                    found = checkPage(browser, base + "/layout-check.html" + query, tag, width, shotDir)
                    for f in found:
                        f["page"] = f"layout-check {tag} @{width}"
                        report.append(f)
                    print(f"layout-check {tag} @{width}: {len(found)} findings", flush=True)
            for width in widths:
                found = checkPage(browser, base + "/unit-preview.html", "preview", width, "")
                for f in found:
                    f["page"] = f"unit-preview @{width}"
                    report.append(f)
                print(f"unit-preview @{width}: {len(found)} findings", flush=True)
            browser.close()
    finally:
        server.terminate()
    for f in report:
        print(json.dumps(f, ensure_ascii=False))
    if report:
        print(f"{len(report)} layout problems found")
        return 1
    print("No layout problems found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
