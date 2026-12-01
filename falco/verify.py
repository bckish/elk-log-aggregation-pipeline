"""Send only fabricated benign Kubernetes audit records; verify actual Falco alert routing."""
import json
import time
import uuid
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def event(namespace, name, verb):
    stamp = datetime.now(timezone.utc).isoformat()
    return {"apiVersion": "audit.k8s.io/v1", "kind": "Event", "level": "Metadata",
            "auditID": str(uuid.uuid4()), "stage": "ResponseComplete", "verb": verb,
            "requestURI": f"/api/v1/namespaces/{namespace}/configmaps/{name}",
            "user": {"username": "synthetic-reviewer", "groups": ["synthetic"]},
            "objectRef": {"resource": "configmaps", "namespace": namespace, "name": name,
                          "apiVersion": "v1"},
            "responseStatus": {"code": 201 if verb == "create" else 200},
            "requestReceivedTimestamp": stamp, "stageTimestamp": stamp}


def get_alerts():
    with urlopen("http://sink:8080/alerts", timeout=3) as response:
        return json.load(response)


def send(events):
    payload = {"apiVersion": "audit.k8s.io/v1", "kind": "EventList", "items": events}
    request = Request("http://falco:9765/k8s-audit", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        assert 200 <= response.status < 300


for _ in range(90):
    try:
        assert get_alerts() == []
        with urlopen("http://sidekick:2801/healthz", timeout=3):
            pass
        try:
            urlopen("http://falco:9765/k8s-audit", timeout=3).close()
        except HTTPError:
            pass  # listener is live, GET is not its audit ingestion method
        break
    except (OSError, URLError):
        time.sleep(2)
else:
    raise RuntimeError("local pipeline not ready")
send([event("portfolio-audit-lab", "benign-configuration", "create"),
      event("portfolio-audit-lab", "normal-read", "get"),
      event("unrelated-fixture", "normal-create", "create")])
for _ in range(60):
    records = get_alerts()
    if records:
        break
    time.sleep(1)
time.sleep(3)
records = get_alerts()
assert len(records) == 1, records
record = records[0]
assert record["rule"] == "Synthetic configuration change review"
assert record["priority"].lower() == "warning"
assert record["source"] == "k8s_audit"
assert record["output_fields"]["ka.target.namespace"] == "portfolio-audit-lab"
assert record["output_fields"]["ka.target.name"] == "benign-configuration"
print("PASS: actual Falco audit plugin matched one benign configuration event; Falcosidekick forwarded its exact alert; two normal controls were silent")
