"""Run against the host port or inside the running app container."""
import json
import sys
import time
from http.client import HTTPConnection

cases = [("/pace?km=5&seconds=1500", 200), ("/pace?km=10&seconds=2700", 200),
         ("/pace?km=0&seconds=100", 400), ("/demo/failure", 503)]
for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 6):
    for path, expected in cases:
        conn = HTTPConnection("127.0.0.1", 8000, timeout=4)
        conn.request("GET", path)
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        print(i + 1, path, response.status, json.dumps(data), flush=True)
        if response.status != expected or (expected == 200 and data["pace"] !=
                                            ("5:00" if "km=5" in path else "4:30")):
            raise SystemExit("Unexpected response. Check DEMO_MODE=1.")
        time.sleep(0.5)
