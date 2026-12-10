"""Z-TEXT Info over stdio, for Glama and other MCP clients that start the server themselves.

Same tools and facts as ZTextInfoServer.py, one JSON-RPC message per line.
Info and links only. No messaging, no keys, no wallet actions. Nothing is logged.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("ZTEXTINFO_FACTS", os.path.join(HERE, "..", "data", "ZTextFacts.json"))

from ZTextInfoServer import handle_one, rpc_error  # noqa: E402


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply = rpc_error(None, -32700, "Parse error")
        else:
            if isinstance(msg, list):
                replies = [r for r in (handle_one(m) for m in msg) if r is not None]
                reply = replies or None
            else:
                reply = handle_one(msg)
        if reply is not None:
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
