#serves the built tools gallery with the app content security policy, opens every tool page at 1280 and 400 px,
#saves full page screenshots and lists console errors and csp violations
import functools
import http.server
import os
import socketserver
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

webDir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(webDir), "backend"))
from learnanything.api.security import contentPolicy

galleryDir = "/tmp/la-tools-gallery"
shotsDir = "/tmp/la-tool-shots"
widths = [1280, 400]
#pages of the gallery, webgl views are split so one page stays under the browser context limit
#a csp violation in the page becomes a console error the check can see
violationScript = ("document.addEventListener('securitypolicyviolation', "
                   "e => console.error('CSP ' + e.violatedDirective + ' ' + e.blockedURI))")
pages = [["mermaid", 0, 99], ["abcjs", 0, 99], ["mol3d", 0, 6], ["mol3d", 6, 99], ["leaflet", 0, 99],
         ["jsxgraph", 0, 99], ["excalidraw", 0, 5], ["excalidraw", 5, 99]]


#a static file handler that sends the same csp header as the app
class Handler(http.server.SimpleHTTPRequestHandler):

    #rule 0: http.server calls this method by its own name
    def end_headers(self):
        self.send_header("Content-Security-Policy", contentPolicy)
        super().end_headers()

    #rule 0: http.server calls this method by its own name
    def log_message(self, *args):
        pass


def build():
    cmd = ["npx", "vite", "build", "--config", "vite.gallery.config.ts"]
    result = subprocess.run(cmd, cwd=webDir, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout[-2000:])
        print(result.stderr[-2000:])
        return False
    return True


#excalidraw always lists an esm.sh fallback after our local fonts, the csp refuses it as it should
knownBlocked = "esm.sh/@excalidraw/excalidraw@0.18.1/dist/prod/fonts/"


#keep a console error unless it is the known blocked font fallback
def keepError(problems, message):
    if message.type != "error":
        return
    if knownBlocked in message.text:
        return
    problems.append(f"console error: {message.text[:200]}")


#open one page and return its problems
def checkPage(browser, port, tool, start, end, width):
    context = browser.new_context(viewport={"width": width, "height": 900})
    page = context.new_page()
    problems = []
    #playwright calls a handler with one event, these keep the problems list of this page
    def onConsole(message):
        keepError(problems, message)

    def onError(error):
        problems.append(f"page error: {str(error)[:200]}")

    page.on("console", onConsole)
    page.on("pageerror", onError)
    page.add_init_script(violationScript)
    page.goto(f"http://127.0.0.1:{port}/tools-gallery.html?tool={tool}&from={start}&to={end}")
    page.wait_for_timeout(2500)
    buttons = page.locator("text=Open sketch board")
    for i in range(buttons.count()):
        buttons.nth(0).click()
        page.wait_for_timeout(400)
    page.wait_for_timeout(3000)
    shown = page.locator("[data-gallery-item]").count()
    errors = page.locator(".la-br-error").all_inner_texts()
    for text in errors:
        problems.append(f"renderer error: {text}")
    name = f"{tool}-{start}-{width}.png"
    page.screenshot(path=os.path.join(shotsDir, name), full_page=True)
    context.close()
    return shown, problems


def main():
    if not build():
        return 1
    os.makedirs(shotsDir, exist_ok=True)
    handler = functools.partial(Handler, directory=galleryDir)
    server = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    failed = 0
    with sync_playwright() as p:
        flags = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
        browser = p.chromium.launch(args=flags)
        for tool, start, end in pages:
            for width in widths:
                shown, problems = checkPage(browser, port, tool, start, end, width)
                print(f"{tool} {start} at {width}px: {shown} templates, {len(problems)} problems")
                for problem in problems:
                    print("   ", problem)
                failed += len(problems)
        browser.close()
    server.shutdown()
    print(f"screenshots in {shotsDir}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
