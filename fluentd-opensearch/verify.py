import json
import time
from urllib import request

BASE="http://search:9200"


def http(url,body=None,method=None):
    data=json.dumps(body).encode() if body is not None else None
    req=request.Request(url,data=data,method=method,headers={"Content-Type":"application/json"})
    with request.urlopen(req,timeout=5) as response:
        return response.read()


def search(path,body=None,method=None):
    return json.loads(http(BASE+path,body,method))


def wait(check):
    for _ in range(90):
        try:
            if check(): return
        except (OSError,ValueError,KeyError,IndexError):
            pass
        time.sleep(2)
    raise RuntimeError("Fluentd/OpenSearch verification timed out")


wait(lambda: search("/_cluster/health")["status"] in ("yellow","green"))
search("/checkout-events",{"mappings":{"dynamic":"strict","properties":{"event_id":{"type":"keyword"},"level":{"type":"keyword"},"message":{"type":"text"}}}},"PUT")
events=[{"event_id":"demo-1","level":"info","message":"synthetic checkout accepted"},
        {"event_id":"demo-2","level":"error","message":"synthetic checkout unavailable"},
        {"event_id":"demo-3","level":"error","message":"synthetic payment rejected"}]


def send(event):
    http("http://fluentd:9880/checkout.events",event)
    return True


wait(lambda: send(events[0]))
for event in events[1:]: send(event)
send(events[1])  # identical delivery should keep one document for the event ID


def all_events():
    search("/checkout-events/_refresh",{},"POST")
    return search("/checkout-events/_search",{"size":10,"query":{"match_all":{}}})["hits"]["hits"]


wait(lambda: len(all_events()) == 3)
assert {item["_id"] for item in all_events()} == {event["event_id"] for event in events}
assert {item["_source"]["message"] for item in all_events()} == {event["message"] for event in events}
result=search("/checkout-events/_search",{"size":0,"aggs":{"levels":{"terms":{"field":"level"}}}})
assert {bucket["key"]:bucket["doc_count"] for bucket in result["aggregations"]["levels"]["buckets"]} == {"error":2,"info":1}
print("PASS: Fluentd HTTP input and OpenSearch output; three unique documents, duplicate ID collapsed, two error and one info events")
