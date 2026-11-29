import base64
import json
import os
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


def grafana(path):
    auth = base64.b64encode(f"admin:{os.environ['LAB_GRAFANA_PASSWORD']}".encode()).decode()
    req = urllib.request.Request("http://grafana:3000" + path, headers={"Authorization": f"Basic {auth}"})
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.load(response)


wait_for(lambda: grafana("/api/health")["database"] == "ok", "Grafana database")
wait_for(lambda: grafana("/api/datasources/uid/local-loki")["url"] == "http://loki:3100", "provisioned Loki datasource")
wait_for(lambda: len(grafana("/api/dashboards/uid/synthetic-checkout")["dashboard"]["panels"]) == 2, "provisioned dashboard")
expr = 'sum(count_over_time({service_name="checkout",environment="synthetic",level="error"}[5m]))'
params = urllib.parse.urlencode({"query": expr})
wait_for(lambda: float(grafana("/api/datasources/proxy/uid/local-loki/loki/api/v1/query?" + params)["data"]["result"][0]["value"][1]) == 1., "Grafana datasource error count")
print("PASS: Grafana provisioned dashboard and authenticated Loki datasource query returned exactly one error")
