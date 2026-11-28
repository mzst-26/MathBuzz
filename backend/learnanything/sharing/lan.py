#an optional temporary link on the local network, off until switched on, one package, read only, 15 minutes
import hmac
import os
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer

from .common import ShareError
from .common import limits
from .common import slugOf

#seconds a link works
linkSeconds = 15 * 60
#wrong requests before the link closes itself
maxMisses = 20
#downloads before the link closes itself
maxDownloads = 10


#the address of this machine on the local network or an empty text when there is none
def lanAddress():
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        #a udp connect sends nothing, it only makes the system choose the outgoing address
        probe.connect(("192.0.2.1", 9))
        found = probe.getsockname()[0]
    except OSError:
        found = ""
    finally:
        probe.close()
    if found.startswith("127.") or found == "0.0.0.0":
        return ""
    return found


#the request handler class of one link, it serves the one fixed path and nothing else
def makeHandler(link):

    class Handler(BaseHTTPRequestHandler):
        #rule 0: the http server library names this
        protocol_version = "HTTP/1.1"

        #no request lines in the terminal, they would show the token
        #rule 0: the http server library names this
        def log_message(self, *args):
            return None

        def refuse(self, code):
            body = b"Not found"
            self.send_response(code)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        #only the exact path of this link answers
        #rule 0: the http server library names this
        def do_GET(self):
            if link.matches(self.path):
                link.send(self)
                return
            link.miss()
            self.refuse(404)

        #rule 0: the http server library names this
        def do_HEAD(self):
            self.refuse(405)

        #rule 0: the http server library names this
        def do_POST(self):
            self.refuse(405)

        #rule 0: the http server library names this
        do_PUT = do_POST
        #rule 0: the http server library names this
        do_DELETE = do_POST
        #rule 0: the http server library names this
        do_PATCH = do_POST

    return Handler


#one running link, created by start and closed by stop or by its own timer
class LanLink:

    def __init__(self, data, filename, host, ttl):
        self.data = data
        self.filename = filename
        self.token = secrets.token_urlsafe(24)
        self.path = f"/{self.token}/{filename}"
        self.expiresAt = time.time() + ttl
        self.misses = 0
        self.downloads = 0
        self.lock = threading.Lock()
        self.closed = False
        self.server = ThreadingHTTPServer((host, 0), makeHandler(self))
        #rule 0: the http server library names this
        self.server.daemon_threads = True
        self.host = host
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.timer = threading.Timer(ttl, self.stop)
        self.timer.daemon = True

    def begin(self):
        self.thread.start()
        self.timer.start()

    #true only for the exact token path while the link is open, compared in constant time
    def matches(self, path):
        if self.closed or time.time() >= self.expiresAt:
            return False
        return hmac.compare_digest(path.encode("utf-8"), self.path.encode("utf-8"))

    #a wrong request, too many close the link
    def miss(self):
        with self.lock:
            self.misses += 1
            tooMany = self.misses >= maxMisses
        if tooMany:
            threading.Thread(target=self.stop, daemon=True).start()

    #send the package to one client
    def send(self, handler):
        handler.send_response(200)
        handler.send_header("Content-Type", "application/zip")
        handler.send_header("Content-Length", str(len(self.data)))
        handler.send_header("Content-Disposition", f'attachment; filename="{self.filename}"')
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.send_header("Connection", "close")
        handler.end_headers()
        handler.wfile.write(self.data)
        with self.lock:
            self.downloads += 1
            done = self.downloads >= maxDownloads
        if done:
            threading.Thread(target=self.stop, daemon=True).start()

    #close the port and forget the package
    def stop(self):
        with self.lock:
            if self.closed:
                return
            self.closed = True
        self.timer.cancel()
        self.server.shutdown()
        self.server.server_close()
        self.data = b""

    def info(self, shown):
        remaining = max(0, int(self.expiresAt - time.time()))
        return {"active": not self.closed, "url": f"http://{shown}:{self.port}{self.path}", "port": self.port,
                "expiresAt": self.expiresAt, "secondsLeft": remaining, "downloads": self.downloads,
                "filename": self.filename}


#the one link of this app at a time
class LanShare:

    def __init__(self, addressOf=None, ttl=linkSeconds):
        self.link = None
        self.shown = ""
        self.lock = threading.Lock()
        self.ttl = ttl
        self.addressOf = addressOf or lanAddress
        #a test may bind to loopback by giving this
        self.bindHost = None

    #switch a link on for one package file, an older link is closed first
    def start(self, packagePath, title):
        address = self.addressOf()
        host = self.bindHost or address
        if not host:
            raise ShareError("No local network address was found, so a link cannot be made. Connect to a network "
                             "or send the file another way.", 409)
        if os.path.getsize(packagePath) > limits["packageBytes"]:
            raise ShareError("The package is too large to share by link", 413)
        with open(packagePath, "rb") as f:
            data = f.read()
        with self.lock:
            if self.link is not None:
                self.link.stop()
            self.link = LanLink(data, slugOf(title) + ".lacourse", host, self.ttl)
            self.link.begin()
            self.shown = address or host
            return self.link.info(self.shown)

    #the state of the link, active false when none is open
    def status(self):
        with self.lock:
            link = self.link
            if link is None or link.closed or time.time() >= link.expiresAt:
                return {"active": False}
            return link.info(self.shown)

    #switch the link off
    def stop(self):
        with self.lock:
            link = self.link
            self.link = None
        if link is not None:
            link.stop()
        return {"active": False}
