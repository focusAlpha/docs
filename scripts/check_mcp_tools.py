#!/usr/bin/env python3
"""Compare the MCP tool reference (mcp-tools.mdx) with the tools the MCP server serves.

The server's own catalog (`list_datasets`) names every tool; this says which ones the reference has no row for and
which rows name a tool the server does not have (FOC-883: the reference had 82 of 98). Run it before a docs change
that touches tools, and whenever the server gains one:

    FOCUSALPHA_API_KEY=fa_live_... python3 scripts/check_mcp_tools.py      # ask the live server
    python3 scripts/check_mcp_tools.py --file saved-list-datasets.json     # or a saved answer
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MCP_URL = os.environ.get("FOCUSALPHA_MCP_URL", "https://mcp.focusalpha.ai/mcp")


def live_datasets():
    if "--file" in sys.argv:
        return json.loads(Path(sys.argv[sys.argv.index("--file") + 1]).read_text())["datasets"]
    key = os.environ.get("FOCUSALPHA_API_KEY")
    if not key:
        sys.exit("Pass --file <saved list_datasets answer> or set FOCUSALPHA_API_KEY.")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "list_datasets", "arguments": {}}}).encode()
    req = urllib.request.Request(MCP_URL, data=body, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    raw = urllib.request.urlopen(req, timeout=60).read().decode()
    if not raw.lstrip().startswith("{"):  # Streamable HTTP may answer as SSE
        raw = "".join(line[5:] for line in raw.splitlines() if line.startswith("data:"))
    return json.loads(json.loads(raw)["result"]["content"][0]["text"])["datasets"]


def main():
    live = {t for d in live_datasets() for t in d["tools"]} | {"list_datasets"}
    rows = set(re.findall(r"^\| `([a-z0-9_]+)` \|", (ROOT / "mcp-tools.mdx").read_text(), re.M))
    missing, extra = sorted(live - rows), sorted(rows - live)
    print(f"the server has {len(live)} tools; the reference has {len(rows)} rows.")
    if missing:
        print("\nNo row in mcp-tools.mdx (add one):\n  " + "\n  ".join(missing))
    if extra:
        print("\nA row for a tool the server does not have (remove or rename):\n  " + "\n  ".join(extra))
    sys.exit(1 if missing or extra else 0)


if __name__ == "__main__":
    main()
