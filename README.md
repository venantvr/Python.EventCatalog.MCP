# Domain event catalog

An MCP server that tells the agent **which domain events already exist, who listens to them, and whether a change would break someone**.

The agent works in the Sales repository and wants to rename a field of `OrderPlaced`. Nothing in this repository says that Payment and Analytics read this field. The information lives in the schema registry and in the contracts of the other teams.

## Start

```bash
./setup.sh                  # starts Redpanda (Kafka-compatible) and its schema registry and installs the server
.venv/bin/python demo.py    # plays the agent, scene by scene
```

You need Docker and Python 3.10 or later. Port used: `127.0.0.1:18081`. To stop and erase everything: `docker compose down -v`.

Then open this folder with Claude Code (`.mcp.json`) or VS Code (`.vscode/mcp.json`) and ask:

- *Which events exist, and who listens to them?*
- *I want to rename `amount_cents` in `OrderPlaced`: who breaks?*
- *Which event should I listen to in order to know that a parcel has left?*

Excerpt of `demo.py`:

```text
I am renaming amount_cents to total_cents: is that a problem?
  call     : test_compatibility({'name': 'OrderPlaced', 'avro_schema': '@proposals/breaking.OrderPlaced.avsc'})
  {
    "event": "OrderPlaced",
    "compatible": false,
    "reasons": [
      "{errorType:'READER_FIELD_MISSING_DEFAULT_VALUE', description:'The field 'total_cents' at path '/fields/1' in the new schema has no default value and is missing in the old schema', additionalInfo:'total_cents'}",
      "{errorType:'READER_FIELD_MISSING_DEFAULT_VALUE', description:'The field 'amount_cents' at path '/fields/1' in the old schema has no default value and is missing in the new schema', additionalInfo:'amount_cents'}"
    ],
    "affected_services": [
      "analytics",
      "payment"
    ]
  }
  remember : Advice given in a second, inside the IDE. The real refusal comes from check_ci.py.
```

## How it works

```mermaid
flowchart LR
  agent["Agent"] --> mcp["MCP server"] --> proxy["nginx<br/>read only"] --> registry[("Schema registry")]
  proxy --> contracts["AsyncAPI contracts<br/>of each service"]
  ci["check_ci.py<br/>blocks the merge"] --> proxy
```

| Tool | Use |
| --- | --- |
| `list_events` | Every published domain event, with its producers and consumers. Read it before creating a new one. |
| `read_event` | The contract in force for an event: version, fields, producers and consumers. |
| `test_compatibility` | Asks the registry whether a new version would break existing services. Registers nothing. |

Everything is in [`mcp_events_ro.py`](mcp_events_ro.py). The data is fictional: a small online shop.

## Who guarantees read-only access?

An nginx proxy, the only open port. It lets reads through, plus the compatibility test, which writes nothing. The registry itself is not reachable from your machine.

```bash
.venv/bin/python check_lock.py    # tries to write without going through the MCP server
```

A sentence such as “you must not write” in a prompt guarantees nothing. And read only does not mean harmless, because whatever is read is sent to an LLM:

| Risk | Here | Answer |
| --- | --- | --- |
| Information disclosure | The names of personal fields leave for an LLM | Only the structure goes out, never a message. Fields are flagged `[PERSONAL]` |
| Tampering | The agent registers a schema or turns the checks off | Refused by the proxy: see `check_lock.py` |
| Prompt injection | An order hidden in the description of a schema | Schemas are reviewed before they are registered. The agent still has to treat them as data |

## The gate stays in CI

```bash
.venv/bin/python check_ci.py proposals/breaking.OrderPlaced.avsc   # code 1
.venv/bin/python check_ci.py proposals/safe.OrderPlaced.avsc       # code 0
```

The registry applies the `FULL` rule: a new version must read the old messages, and the old code must read the new ones.

The MCP server **advises**, and an agent may ignore advice. `check_ci.py` **blocks**: run it in the CI of every repository.

## Use it for real

Set `REGISTRY_URL` to a proxy like this one, placed in front of your registry (the API is the one of Confluent Schema Registry), and publish the AsyncAPI contract of each service in `/asyncapi/`. If your registry requires a key, add the header in `call()`.

**Do not install it if** a single repository contains all producers and consumers: the agent can simply search the code.

## Limits

- Consumers are the ones declared in AsyncAPI. A service that listens without saying so stays invisible.
- The registry checks the shape of a message, not its meaning: a field that keeps its name but changes its unit gets through.

---

Same family: [ReadModel](https://github.com/venantvr/Python.ReadModel.MCP) · [ContextMap](https://github.com/venantvr/Python.ContextMap.MCP) · [Ownership](https://github.com/venantvr/Python.Ownership.MCP) · [Glossary](https://github.com/venantvr/Python.Glossary.MCP) · [Coupling](https://github.com/venantvr/Python.Coupling.MCP) · [ADR](https://github.com/venantvr/Python.ADR.MCP)

Teaching code, with the passwords and tokens of a local demonstration. Not production-ready.
