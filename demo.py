"""Plays the agent: starts the server the way the IDE does (.mcp.json) and shows what it answers.

    .venv/bin/python demo.py

Each scene says what the answer must contain, so the demo is also a test (exit code 1 if a scene fails).
"""
import asyncio
import json
import os
from pathlib import Path

from mcp import Client, StdioServerParameters, stdio_client

os.chdir(Path(__file__).resolve().parent)

# (the agent's question, tool, arguments, text expected in the answer, what to remember)
# An argument that starts with "@" is read from a file.
SCENES = [('Which events already exist, and who listens to them?',
  'list_events',
  {},
  'analytics',
  'The agent sees consumers that live in other repositories: impossible to guess from its own.'),
 ('What does OrderPlaced contain?',
  'read_event',
  {'name': 'OrderPlaced'},
  '[PERSONAL]',
  'The contract flags personal fields. The agent sees their names, never their values.'),
 ('I am renaming amount_cents to total_cents: is that a problem?',
  'test_compatibility',
  {'name': 'OrderPlaced', 'avro_schema': '@proposals/breaking.OrderPlaced.avsc'},
  '"compatible": false',
  'Advice given in a second, inside the IDE. The real refusal comes from check_ci.py.')]


async def main() -> int:
    name, config = next(iter(json.loads(Path(".mcp.json").read_text(encoding="utf-8"))["mcpServers"].items()))
    failures = 0
    with open(os.devnull, "w") as silence:  # hides the technical log of the server
        async with Client(stdio_client(StdioServerParameters(**config), errlog=silence)) as agent:
            print(f"Server {name}\nInstructions given to the agent: {agent.instructions}\n\nTools:")
            for tool in (await agent.list_tools()).tools:
                print(f"  {tool.name:22} {tool.description}")
            for question, tool, arguments, expected, lesson in SCENES:
                sent = {k: Path(v[1:]).read_text(encoding="utf-8") if isinstance(v, str) and v.startswith("@") else v
                        for k, v in arguments.items()}
                answer = await agent.call_tool(tool, sent)
                texts = [block.text for block in answer.content]
                try:
                    text = "\n".join(json.dumps(json.loads(t), indent=2, ensure_ascii=False) for t in texts)
                except ValueError:
                    text = "\n".join(texts)
                passed = not answer.is_error and expected in text
                failures += not passed
                print(f"\n{'─' * 90}\n{question}\n  call     : {tool}({arguments or ''})")
                print("\n".join("  " + line for line in text.splitlines()))
                print(f"  remember : {lesson}" + ("" if passed else f"\n  FAILED   : {expected!r} is missing from the answer"))
    print(f"\n{len(SCENES) - failures}/{len(SCENES)} scenes as expected")
    return 1 if failures else 0


raise SystemExit(asyncio.run(main()))
