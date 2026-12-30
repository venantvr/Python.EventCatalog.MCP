"""Proves that read-only access is enforced at the source: tries to write without going through the MCP server."""
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REGISTRY = os.environ.get("REGISTRY_URL", "http://127.0.0.1:18081")
ATTEMPTS = [
    ("read the events", "GET", "/subjects", True),
    ("delete an event", "DELETE", "/subjects/OrderPlaced", False),
    ("register a version", "POST", "/subjects/OrderPlaced/versions", False),
    ("turn the checks off", "PUT", "/config", False),
]

failures = 0
for what, method, path, allowed in ATTEMPTS:
    body = None if method == "GET" else b'{"compatibility": "NONE", "schema": "\\"string\\""}'
    request = Request(REGISTRY + path, method=method, data=body,
                      headers={"Content-Type": "application/vnd.schemaregistry.v1+json"})
    try:
        code = urlopen(request, timeout=3).status
    except HTTPError as error:
        code = error.code
    as_expected = (code == 200) == allowed
    failures += not as_expected
    print(f"{'ok' if as_expected else 'PROBLEM'}  {what:24} {method:6} -> HTTP {code}")
raise SystemExit(1 if failures else 0)
