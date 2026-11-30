"""Synthetic OpenSearch replication/election checks on the isolated Compose network."""
import json
import sys
import time
from urllib.request import Request, urlopen


def call(host, path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(f"http://{host}:9200{path}", data=data, method=method,
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def ready(host, nodes, status):
    for _ in range(120):
        try:
            state = call(host, "/_cluster/health")
            if state["number_of_nodes"] == nodes and state["status"] == status:
                return state
        except (OSError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError(f"cluster not ready: {nodes} nodes, {status}")


def manager(host):
    result = call(host, "/_cat/cluster_manager?format=json")
    assert len(result) == 1
    return result[0]["node"]


def records(host):
    result = call(host, "/records/_search?size=10&sort=sequence:asc")
    return [hit["_source"]["value"] for hit in result["hits"]["hits"]]


if sys.argv[1] == "seed":
    host = "search1"
    ready(host, 3, "green")
    assert call(host, "/records", "PUT", {"settings": {"number_of_shards": 1, "number_of_replicas": 2}})["acknowledged"]
    ready(host, 3, "green")
    for number, value in enumerate(("first", "second"), 1):
        result = call(host, f"/records/_doc/{number}?wait_for_active_shards=all&refresh=true",
                      "PUT", {"sequence": number, "value": value})
        assert result["_shards"]["successful"] == 3
    assert records(host) == ["first", "second"]
    print(manager(host))
elif sys.argv[1] == "failover":
    old = sys.argv[2]
    host = next(h for h in ("search1", "search2", "search3") if h != old)
    state = ready(host, 2, "yellow")
    assert state["active_primary_shards"] >= 1
    assert manager(host) != old
    assert records(host) == ["first", "second"]
    result = call(host, "/records/_doc/3?wait_for_active_shards=2&refresh=true", "PUT",
                  {"sequence": 3, "value": "after-election"})
    assert result["_shards"]["successful"] == 2
    assert records(host) == ["first", "second", "after-election"]
    print("PASS: OpenSearch three-node replica set, manager election, exact records and write on two surviving nodes")
else:
    raise SystemExit("expected seed or failover")
