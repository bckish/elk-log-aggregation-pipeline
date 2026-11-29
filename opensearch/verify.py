"""Verify indexing, typed fields and aggregation using only synthetic logs."""
import json
import time
import urllib.request

BASE = "http://search:9200"


def call(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


deadline = time.monotonic() + 180
while time.monotonic() < deadline:
    try:
        if call("/_cluster/health")["status"] in ("yellow", "green"):
            break
    except OSError:
        pass
    time.sleep(3)
else:
    raise RuntimeError("OpenSearch did not start")

index = "/synthetic-checkout"
call(index, "PUT", {"settings": {"number_of_shards": 1, "number_of_replicas": 0}, "mappings": {"dynamic": "strict", "properties": {"service": {"type": "keyword"}, "level": {"type": "keyword"}, "message": {"type": "text"}, "timestamp": {"type": "date"}}}})
events = [
    {"service": "checkout", "level": "info", "message": "synthetic order accepted", "timestamp": "2026-01-01T12:00:00Z"},
    {"service": "checkout", "level": "error", "message": "synthetic order declined", "timestamp": "2026-01-01T12:01:00Z"},
    {"service": "inventory", "level": "error", "message": "synthetic inventory event", "timestamp": "2026-01-01T12:02:00Z"},
]
for ident, event in enumerate(events):
    call(f"{index}/_doc/{ident}?refresh=true", "PUT", event)
response = call(index + "/_search", "POST", {"query": {"bool": {"filter": [{"term": {"service": "checkout"}}, {"term": {"level": "error"}}]}}})
assert response["hits"]["total"]["value"] == 1
assert response["hits"]["hits"][0]["_source"] == events[1]
aggregation = call(index + "/_search", "POST", {"size": 0, "aggs": {"levels": {"terms": {"field": "level"}}}})
assert {item["key"]: item["doc_count"] for item in aggregation["aggregations"]["levels"]["buckets"]} == {"error": 2, "info": 1}
print("PASS: OpenSearch indexed three synthetic events, filtered the checkout error and returned exact level counts")
