"""LocalMind Pi Browser app backend — stdlib only.

Pi Platform API integration (server-side only):
- POST /api/pi/auth              verify accessToken via GET /v2/me (Bearer)
- POST /api/pi/payments/approve  POST /v2/payments/{id}/approve  (Key)
- POST /api/pi/payments/complete POST /v2/payments/{id}/complete (Key)
- GET  /validation-key.txt       domain ownership proof for Developer Portal
- GET  /api/health, / (static index.html), /privacy

Secrets come from environment only: PI_API_KEY, PI_VALIDATION_KEY.
Never put the Server API Key in client code.
"""
import json, os, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

PI_API = os.environ.get("PI_API_BASE", "https://api.minepi.com").rstrip("/")
HERE = os.path.dirname(os.path.abspath(__file__))
try:
    INDEX = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
except OSError:
    INDEX = "<!doctype html><meta charset=utf-8><title>LocalMind</title><h1>LocalMind backend</h1><p>Health: /api/health</p>"
PRIVACY = """<!doctype html><meta charset=utf-8><title>LocalMind Privacy Policy</title>
<h1>LocalMind — Privacy Policy</h1>
<p>LocalMind is a Pi Browser app. Document text you paste and AI Readiness
checks are processed in your browser on your device and are not uploaded to
our server. Daily-task streaks are stored only in your browser's local
storage and can be cleared by clearing site data.</p>
<p>Pi Authentication: when you sign in with Pi, our server verifies your Pi
access token with the Pi Platform API to confirm your Pioneer identity
(username). We do not receive your Pi password or wallet passphrase.</p>
<p>Pi Payments: if you buy a premium pack, our server approves and completes
the payment through the Pi Platform API using the payment ID and transaction
ID provided by the Pi SDK. Payment records are kept only as needed to deliver
the purchase and meet accounting obligations.</p>
<p>We collect no other personal data, run no advertising trackers in the core
flow, and never sell data. Contact: via the Pi Developer Console listing.</p>"""


def _call(method, path, headers, body=None):
    req = urllib.request.Request(
        PI_API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {"error": "pi_api_error"}
    except Exception as e:
        return 502, {"error": "pi_api_unreachable", "detail": str(e)[:160]}


def verify_auth(access_token):
    if not access_token or not isinstance(access_token, str):
        return 400, {"error": "accessToken required"}
    code, data = _call("GET", "/v2/me", {"Authorization": f"Bearer {access_token}"})
    if code != 200:
        return 401, {"error": "invalid Pi access token"}
    return 200, {"user": {"uid": data.get("uid"), "username": data.get("username")}}


def _key_headers():
    key = os.environ.get("PI_API_KEY", "")
    return {"Authorization": f"Key {key}"} if key else None


def approve_payment(payment_id):
    if not payment_id:
        return 400, {"error": "paymentId required"}
    h = _key_headers()
    if not h:
        return 503, {"error": "PI_API_KEY not configured on server"}
    code, data = _call("POST", f"/v2/payments/{payment_id}/approve", h, {})
    return (200 if code == 200 else code), data


def complete_payment(payment_id, txid):
    if not payment_id or not txid:
        return 400, {"error": "paymentId and txid required"}
    h = _key_headers()
    if not h:
        return 503, {"error": "PI_API_KEY not configured on server"}
    code, data = _call("POST", f"/v2/payments/{payment_id}/complete", h, {"txid": txid})
    return (200 if code == 200 else code), data


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body, ctype, code=200):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Access-Control-Allow-Origin", os.environ.get("CORS_ORIGIN", "https://kavili-prog.github.io"))
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.end_headers()
        self.wfile.write(b)

    def _json(self, obj, code=200):
        self._send(json.dumps(obj), "application/json", code)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(INDEX, "text/html; charset=utf-8")
        elif self.path == "/privacy":
            self._send(PRIVACY, "text/html; charset=utf-8")
        elif self.path == "/validation-key.txt":
            key = os.environ.get("PI_VALIDATION_KEY", "")
            self._send(key, "text/plain", 200 if key else 404)
        elif self.path == "/api/health":
            self._json({"ok": True, "app": "LocalMind", "version": "pi-0.1.0",
                        "pi_api_key_configured": bool(os.environ.get("PI_API_KEY"))})
        else:
            self._json({"error": "not found"}, 404)

    def do_OPTIONS(self):
        self._send("", "text/plain", 204)

    def do_POST(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception:
            data = {}
        routes = {
            "/api/pi/auth": lambda: verify_auth(data.get("accessToken")),
            "/api/pi/payments/approve": lambda: approve_payment(data.get("paymentId")),
            "/api/pi/payments/complete": lambda: complete_payment(data.get("paymentId"), data.get("txid")),
        }
        if self.path in routes:
            code, obj = routes[self.path]()
            self._json(obj, code)
        else:
            self._json({"error": "not found"}, 404)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8788"))
    print(f"LocalMind Pi app on http://127.0.0.1:{port}")
    HTTPServer(("0.0.0.0", port), H).serve_forever()
