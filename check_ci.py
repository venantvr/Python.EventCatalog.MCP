"""The gate: exits with code 1 if a proposed schema breaks a consumer.

    .venv/bin/python check_ci.py proposals/breaking.OrderPlaced.avsc

The event name is the schema's "name" field. Same question to the registry as the MCP tool, but blocking here.
"""
import json
import sys
from pathlib import Path

from mcp_events_ro import test_compatibility

if len(sys.argv) < 2:
    sys.exit("Usage: check_ci.py schema.avsc [other.avsc ...]")

rejected = 0
for path in sys.argv[1:]:
    schema = Path(path).read_text(encoding="utf-8")
    advice = test_compatibility(json.loads(schema)["name"], schema)
    print(f"{'ACCEPTED' if advice['compatible'] else 'REJECTED'}  {path}")
    if not advice["compatible"]:
        rejected += 1
        print("          affected services:", ", ".join(advice["affected_services"]) or "none known")
        for reason in advice["reasons"]:
            print("         ", reason)
sys.exit(1 if rejected else 0)
