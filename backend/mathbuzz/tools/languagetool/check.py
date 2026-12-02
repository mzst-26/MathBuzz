#starts languagetool-server on a free local port for one call, checks a text, stops it and writes result.json
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request


#a free port on the loopback address
def freePort():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


#one local request, no proxy is ever used
def call(url, data=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
    with opener.open(urllib.request.Request(url, data=body), timeout=60) as reply:
        return json.loads(reply.read().decode("utf-8"))


#wait until the server lists its languages, a java start takes a few seconds
def waitReady(base, proc):
    for i in range(120):
        if proc.poll() is not None:
            return False
        try:
            call(base + "/v2/languages")
            return True
        except Exception:
            time.sleep(0.5)
    return False


#the first four suggested replacements
def replacementsOf(match):
    found = []
    for item in match.get("replacements", [])[:4]:
        found.append(item.get("value", ""))
    return found


#one issue for the student
def issueOf(match):
    context = match.get("context", {})
    rule = match.get("rule", {})
    return {"message": match.get("message", ""), "offset": match.get("offset", 0), "length": match.get("length", 0),
            "category": rule.get("category", {}).get("id", "OTHER"), "rule": rule.get("id", ""),
            "replacements": replacementsOf(match), "excerpt": context.get("text", "")}


#the arguments are the output folder, the server command, the language, the level, skipped categories and the text file
def main(argv):
    out, server, language, level, skipped, textFile = argv[1:7]
    with open(textFile, encoding="utf-8") as f:
        text = f.read()
    port = freePort()
    proc = subprocess.Popen([server, "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            stdin=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        if not waitReady(base, proc):
            sys.stderr.write("Error: languagetool-server did not start (is Java installed?)\n")
            return 1
        form = {"language": language, "text": text, "level": level}
        if skipped:
            form["disabledCategories"] = skipped
        reply = call(base + "/v2/check", form)
    except Exception as error:
        sys.stderr.write("Error: " + str(error)[:200] + "\n")
        return 1
    finally:
        proc.terminate()
    issues = []
    counts = {}
    for match in reply.get("matches", []):
        item = issueOf(match)
        issues.append(item)
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    result = {"language": reply.get("language", {}).get("name", language), "issues": issues[:100], "total": len(issues),
              "byCategory": counts}
    with open(os.path.join(out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return 0


sys.exit(main(sys.argv))
