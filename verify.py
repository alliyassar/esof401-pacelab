"""Check a running deployment, including data from both Grafana backends."""
import json
import subprocess
import sys
import time
from urllib.parse import urlencode
from urllib.request import urlopen


def fetch(port, path, params=None):
    url = f"http://127.0.0.1:{port}{path}"
    if params:
        url += "?" + urlencode(params)
    with urlopen(url, timeout=4) as res:
        return res.read().decode()


def wait(check):
    for _ in range(60):
        try:
            if check():
                return
        except (OSError, ValueError, KeyError, IndexError) as error:
            print("Waiting:", error)
        time.sleep(2)
    raise SystemExit(f"Timeout in {check.__name__}")


def ready():
    return (json.loads(fetch(8000, "/health"))["status"] == "ok"
            and "ready" == fetch(3100, "/ready").strip()
            and json.loads(fetch(3000, "/api/health"))["database"] == "ok"
            and fetch(9090, "/-/ready"))


def observed():
    for uid in ["pace-overview", "pace-logs"]:
        if not json.loads(fetch(3000, "/api/dashboards/uid/" + uid))["dashboard"]["panels"]:
            return False
    for code in ("200", "400", "503"):
        query = 'pace_requests_total{job="pacelab",route!="/health",status="' + code + '"}'
        values = json.loads(fetch(9090, "/api/v1/query", {"query": query}))["data"]["result"]
        if not values or float(values[0]["value"][1]) < 1:
            return False
    logs = json.loads(fetch(3100, "/loki/api/v1/query_range",
                            {"query": '{service="pacelab",level="error"}', "limit": 20}))
    return any(json.loads(line)["request_id"] == last_error
               for stream in logs["data"]["result"] for _, line in stream["values"])


if __name__ == "__main__":
    wait(ready)
    run = subprocess.run([sys.executable, "traffic.py", "6"], capture_output=True,
                         text=True, check=True)
    print(run.stdout)
    import ast
    last_error = ast.literal_eval(run.stdout.strip().splitlines()[-1].split(" ", 3)[3])["request_id"]
    wait(observed)
    print("PaceLab | Ali Yaşar | HTTP 200/400/503, dashboards and Loki request ID verified")
