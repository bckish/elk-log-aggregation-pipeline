import json
import sys
import time
from urllib import error, parse, request


def get(url):
    with request.urlopen(url,timeout=3) as response:
        return response.read()


def query(expression):
    params=parse.urlencode({"query":expression,"limit":100})
    result=json.loads(get("http://loki:3100/loki/api/v1/query_range?"+params))
    return [json.loads(item[1]) for stream in result["data"]["result"] for item in stream["values"]]


def wait(check):
    for _ in range(90):
        try:
            if check(): return
        except (OSError,ValueError,KeyError):
            pass
        time.sleep(2)
    raise RuntimeError("log pipeline timed out")


wait(lambda: b"ready" in get("http://loki:3100/ready"))
wait(lambda: get("http://checkout:8080/healthz") == b"synthetic")
assert get("http://checkout:8080/ok") == b"synthetic"
try:
    get("http://checkout:8080/error")
except error.HTTPError as exc:
    assert exc.code == 503
    exc.close()
else:
    raise AssertionError("expected synthetic error")
selector='{namespace="'+sys.argv[1]+'",service_name="checkout-log-fixture"'
expected={"synthetic checkout accepted","synthetic checkout unavailable"}
wait(lambda: {item["message"] for item in query(selector+'}')} == expected)
wait(lambda: [item["message"] for item in query(selector+',level="error"}')] == ["synthetic checkout unavailable"])
print("PASS: actual Kubernetes pod stdout shipped by Alloy; Loki returned both events and exactly one error")
