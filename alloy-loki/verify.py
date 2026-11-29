import json
import pathlib
import time
import urllib.parse
import urllib.request

BASE = "http://loki:3100"
EXPECTED = {"info": "synthetic checkout accepted", "error": "synthetic checkout declined"}


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=3) as response:
        return response.read()


def query(expression):
    params = urllib.parse.urlencode({"query": expression, "limit": 50})
    data = json.loads(get("/loki/api/v1/query_range?" + params))
    return [json.loads(value[1]) for stream in data["data"]["result"] for value in stream["values"]]


def wait_for(check, description):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except (OSError, KeyError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError(f"Timed out waiting for {description}")


wait_for(lambda: b"ready" in get("/ready"), "Loki readiness")
pathlib.Path("/logs/checkout.log").write_text("".join(json.dumps({"level": level, "message": message}) + "\n" for level, message in EXPECTED.items()))
selector = '{service_name="checkout",environment="synthetic"'
wait_for(lambda: {item["message"] for item in query(selector + '}')} == set(EXPECTED.values()), "both ingested log entries")
wait_for(lambda: [item["message"] for item in query(selector + ',level="error"}')] == [EXPECTED["error"]], "error-only label filtering")
print("PASS: both structured events shipped through Alloy; Loki label filter returned only the synthetic error")
