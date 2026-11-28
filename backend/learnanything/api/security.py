#local app hardening, host allow list, origin check, a per launch token and strict security headers
import secrets

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

#wasm-unsafe-eval lets the browser compile WebAssembly for the local voice, eval of javascript stays blocked
contentPolicy = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; "
                 "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
                 "font-src 'self' data:; connect-src 'self'; frame-src 'self'; frame-ancestors 'none'; "
                 "object-src 'none'; base-uri 'none'; form-action 'self'")
safeMethods = ("GET", "HEAD", "OPTIONS")
localHosts = ("localhost", "127.0.0.1", "[::1]")


#the security headers every response carries, a route may set its own CSP or COEP first
def harden(response, path):
    response.headers.setdefault("Content-Security-Policy", contentPolicy)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers.setdefault("Cross-Origin-Embedder-Policy", "require-corp")
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


#a new random token for one launch of the app
def newToken():
    return secrets.token_urlsafe(32)


#a refusal made before any route runs, with the same headers
def refuse(status, detail, path):
    return harden(JSONResponse({"detail": detail}, status_code=status), path)


#checks every request before it reaches a route
class SecurityMiddleware(BaseHTTPMiddleware):

    def __init__(self, app, token, port, allowedHosts=None):
        super().__init__(app)
        self.token = token
        hosts = set(allowedHosts or localHosts)
        self.hosts = set(hosts)
        #only the exact origin of the page may change state, an origin without the port is another site
        self.origins = set()
        for host in hosts:
            self.hosts.add(f"{host}:{port}")
            self.origins.add(f"http://{host}:{port}")

    async def dispatch(self, request, callNext):
        host = request.headers.get("host", "")
        path = request.url.path
        if host not in self.hosts:
            return refuse(421, "Host not allowed", path)
        if path.startswith("/api/"):
            if request.method not in safeMethods:
                origin = request.headers.get("origin")
                if origin is not None and origin not in self.origins:
                    return refuse(403, "Cross-origin request refused", path)
            #the header for fetch, the strict cookie for plain links such as file downloads
            supplied = request.headers.get("x-la-token") or request.cookies.get("la_token", "")
            if not secrets.compare_digest(supplied, self.token):
                return refuse(401, "Missing or invalid app token. Reload the page.", path)
        response = await callNext(request)
        return harden(response, path)
