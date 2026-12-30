import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

REGISTRY = os.environ.get("REGISTRY_URL", "http://127.0.0.1:18081")

mcp = MCPServer("store-events-ro", instructions=(
    "Before creating or changing a domain event, call list_events, then test_compatibility. "
    "These answers are advice: only CI (check_ci.py) allows a merge."))


def call(path: str, body: dict | None = None, missing=None):
    """GET, or POST when a body is given. Returns `missing` if the registry answers 404."""
    request = Request(REGISTRY + path, data=json.dumps(body).encode() if body else None,
                      headers={"Content-Type": "application/vnd.schemaregistry.v1+json"})
    try:
        with urlopen(request, timeout=3) as response:
            return json.load(response)
    except HTTPError as error:
        if error.code == 404 and missing is not None:
            return missing
        raise ToolError(f"The registry refused {path} (HTTP {error.code}).") from None
    except (URLError, TimeoutError):
        raise ToolError("Registry unreachable. Run: docker compose up -d --wait") from None


def roles() -> dict:
    """Who publishes and who receives each event, according to the AsyncAPI contracts of the services."""
    found: dict = {}
    for file in call("/asyncapi/"):
        contract = call("/asyncapi/" + quote(file["name"]))
        for operation in contract["operations"].values():
            channel = operation["channel"]["$ref"].rsplit("/", 1)[-1]
            for event in contract["channels"][channel]["messages"]:
                role = found.setdefault(event, {"producers": [], "consumers": []})
                role["producers" if operation["action"] == "send" else "consumers"].append(contract["info"]["title"])
    return found


@mcp.tool()
def list_events() -> list[dict]:
    """Every published domain event, with its producers and consumers. Read it before creating a new one."""
    known = roles()
    nobody = {"producers": [], "consumers": []}
    return [{"event": name, **known.get(name, nobody)} for name in sorted(call("/subjects"))]


@mcp.tool()
def read_event(name: str) -> dict:
    """The contract in force for an event: version, fields, producers and consumers."""
    version = call(f"/subjects/{quote(name, safe='')}/versions/latest", missing={})
    if not version:
        raise ToolError(f"Unknown event: {name}. Call list_events.")
    schema = json.loads(version["schema"])
    return {"event": name, "version": version["version"], "description": schema.get("doc", ""),
            "fields": schema["fields"], **roles().get(name, {"producers": [], "consumers": []})}


@mcp.tool()
def test_compatibility(name: str, avro_schema: str) -> dict:
    """Asks the registry whether a new version would break existing services. Registers nothing."""
    try:
        json.loads(avro_schema)
    except ValueError:
        raise ToolError("avro_schema must be an Avro schema in JSON format.") from None
    answer = call(f"/compatibility/subjects/{quote(name, safe='')}/versions/latest?verbose=true",
                  {"schema": avro_schema, "schemaType": "AVRO"}, missing={})
    if not answer:
        return {"event": name, "compatible": True, "reasons": ["new event: no existing contract"], "affected_services": []}
    compatible = answer["is_compatible"]
    reasons = [message for message in answer.get("messages", []) if "errorType" in message]
    return {"event": name, "compatible": compatible, "reasons": reasons,
            "affected_services": [] if compatible else roles().get(name, {}).get("consumers", [])}


if __name__ == "__main__":
    mcp.run()
