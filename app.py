"""PaceLab: a running pace API with bounded metrics and JSON event logs."""
import json
import math
import os
import sys
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

OWNER = "Ali Yaşar"
LOCK = Lock()
TOTAL = Counter()
DURATION = Counter()
LOKI = os.getenv("LOKI_URL")


def pace(query):
    args = parse_qs(query, keep_blank_values=True)
    if set(args) != {"km", "seconds"} or any(len(v) != 1 for v in args.values()):
        raise ValueError
    km, seconds = float(args["km"][0]), int(args["seconds"][0])
    if not (math.isfinite(km) and 0.1 <= km <= 200 and 1 <= seconds <= 172800):
        raise ValueError
    minutes, sec = divmod(math.floor(seconds / km + 0.5), 60)
    return {"pace": f"{minutes}:{sec:02d}", "unit": "min/km"}


def metrics():
    with LOCK:
        count, duration = TOTAL.copy(), DURATION.copy()
    rows = ["# TYPE pace_requests_total counter"]
    for (route, status), value in sorted(count.items()):
        rows.append(f'pace_requests_total{{route="{route}",status="{status}"}} {value}')
    rows.append("# TYPE pace_duration_seconds_total counter")
    for route, value in sorted(duration.items()):
        rows.append(f'pace_duration_seconds_total{{route="{route}"}} {value:.9f}')
    return ("\n".join(rows) + "\n").encode()


def log_event(event):
    line = json.dumps(event, ensure_ascii=False)
    print(line, flush=True)
    if LOKI:
        stream = {"stream": {"service": "pacelab", "level": event["level"]},
                  "values": [[str(time.time_ns()), line]]}
        try:
            data = json.dumps({"streams": [stream]}).encode()
            req = Request(LOKI, data, {"Content-Type": "application/json"})
            with urlopen(req, timeout=1):
                pass
        except OSError as exc:
            print(json.dumps({"level": "warning", "event": "loki_unavailable",
                              "reason": str(exc)}), file=sys.stderr, flush=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # One structured completion record per business request.

    def send_body(self, code, body, mime):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        start = time.perf_counter()
        url = urlsplit(self.path)
        route = url.path
        if route == "/metrics":
            return self.send_body(200, metrics(), "text/plain; version=0.0.4; charset=utf-8")
        if route == "/health":
            code, result = 200, {"status": "ok", "service": "PaceLab", "owner": OWNER}
        elif route == "/pace":
            try:
                code, result = 200, pace(url.query)
            except ValueError:
                code, result = 400, {"error": "Use km (0.1-200) and integer seconds (1-172800)"}
        elif route == "/demo/failure" and os.getenv("DEMO_MODE") == "1":
            time.sleep(0.12)
            code, result = 503, {"error": "Simulated timing service outage"}
        else:
            route, code, result = "other", 404, {"error": "Route not found"}
        request_id = uuid4().hex[:12]
        body = json.dumps({**result, "request_id": request_id}, ensure_ascii=False).encode()
        elapsed = time.perf_counter() - start
        with LOCK:
            TOTAL[route, code] += 1
            DURATION[route] += elapsed
        self.send_body(code, body, "application/json; charset=utf-8")
        log_event({"level": "error" if code >= 500 else "warning" if code >= 400 else "info",
                   "event": "request", "route": route, "status": code, "owner": OWNER,
                   "request_id": request_id, "duration_ms": round(elapsed * 1000, 3)})


if __name__ == "__main__":
    address = (os.getenv("HOST", "127.0.0.1"), int(os.getenv("PORT", "8000")))
    ThreadingHTTPServer(address, Handler).serve_forever()
