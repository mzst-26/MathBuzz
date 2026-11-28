#starts kiwix-serve on a free local port for one call, asks it one question, stops it and writes result.json
import html.parser
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ElementTree

#the most characters of an article returned
maxText = 20000


#a free port on the loopback address
def freePort():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


#get one local url, no proxy is ever used
def get(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=15) as reply:
        return reply.read().decode("utf-8", "replace")


#wait until the server answers
def waitReady(base, proc):
    for i in range(60):
        if proc.poll() is not None:
            return False
        try:
            get(base + "/")
            return True
        except Exception:
            time.sleep(0.25)
    return False


#the visible text of an html page
class TextParser(html.parser.HTMLParser):

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0
        self.title = ""
        self.inTitle = False

    #rule 0: HTMLParser calls this method name
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "table", "sup"):
            self.skip += 1
        if tag == "title":
            self.inTitle = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "div"):
            self.parts.append("\n")

    #rule 0: HTMLParser calls this method name
    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "table", "sup") and self.skip > 0:
            self.skip -= 1
        if tag == "title":
            self.inTitle = False

    #rule 0: HTMLParser calls this method name
    def handle_data(self, data):
        if self.inTitle:
            self.title += data
        elif self.skip == 0:
            self.parts.append(data)


#the search results as a list
def parseSearch(text):
    found = []
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return found
    for item in root.iter("item"):
        found.append({"title": (item.findtext("title") or "").strip(), "path": (item.findtext("link") or "").strip(),
                      "snippet": re.sub(r"<[^>]+>", "", item.findtext("description") or "").strip()[:300]})
    return found


#the work, the arguments are the output folder, kiwix-serve, the zim file, the kind, the text and a count
def main(argv):
    out, serve, zim, kind, text, count = argv[1:7]
    book = os.path.basename(zim)[:-4]
    port = freePort()
    proc = subprocess.Popen([serve, "--address=127.0.0.1", f"--port={port}", zim], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        if not waitReady(base, proc):
            sys.stderr.write("Error: kiwix-serve did not start\n")
            return 1
        if kind == "search":
            query = urllib.parse.urlencode({"content": book, "pattern": text, "pageLength": count, "format": "xml"})
            result = {"query": text, "results": parseSearch(get(base + "/search?" + query)), "book": book}
        else:
            page = get(base + "/content/" + book + "/" + urllib.parse.quote(text, safe="/%()"))
            parser = TextParser()
            parser.feed(page)
            body = re.sub(r"\n\s*\n+", "\n\n", "".join(parser.parts)).strip()[:maxText]
            result = {"title": parser.title.strip(), "path": text, "book": book, "text": body}
    except Exception as error:
        sys.stderr.write("Error: " + str(error)[:200] + "\n")
        return 1
    finally:
        proc.terminate()
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


sys.exit(main(sys.argv))
