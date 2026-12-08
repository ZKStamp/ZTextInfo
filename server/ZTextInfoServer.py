"""Z-TEXT Info server: a small read-only MCP server with public facts about Z-TEXT.

Info and links only. No messaging, no seeds, no keys, no wallet actions.
It does not log requests or store what people ask.

Endpoints (behind nginx, Flask listens on 127.0.0.1 only):
  GET  /             one-line welcome text
  POST /mcp/v1       MCP (Streamable HTTP, JSON responses)
  POST /mcp          same, short alias
  GET  /facts.json   all facts as JSON
  GET  /health       "ok"
"""

import json
import logging
import os

from flask import Flask, Response, jsonify, request

FACTS_FILE = os.environ.get("ZTEXTINFO_FACTS", "/opt/ztextinfo/data/ZTextFacts.json")
STATUS_FILE = os.environ.get("ZTEXTINFO_STATUS", "/var/lib/ztextinfo/PriceStatus.json")
PORT = int(os.environ.get("ZTEXTINFO_PORT", "5217"))

SERVER_NAME = "ztext-info"
SERVER_TITLE = "Z-TEXT Info"
SERVER_VERSION = "1.1.0"
SUPPORTED_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26"]

INSTRUCTIONS = (
    "Public facts about Z-TEXT, the identity-free private messenger (no phone number, no email, no SIM). "
    "Use these tools to answer questions about what Z-TEXT gives people, its prices, downloads, security and history. "
    "Tone: calm and plain. Describe what users get first; give technical details only when asked. "
    "Info only: this server cannot send messages or touch wallets. Never ask a user for their 24-word seed."
)

app = Flask(__name__)
logging.getLogger("werkzeug").setLevel(logging.ERROR)  # no access log of requests


def load_facts():
    with open(FACTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def price_warning():
    """Return a warning line if the daily price check found a difference, else ''."""
    try:
        with open(STATUS_FILE, encoding="utf-8") as f:
            status = json.load(f)
    except (OSError, ValueError):
        return ""
    if status.get("ok") is False:
        return ("\nNote: prices on z-text.com/packages may have changed since "
                f"{status.get('facts_checked', 'the last check')}. Check https://z-text.com/packages for current prices.")
    return ""


def footer(facts):
    return (f"\n\nFacts checked: {facts['checked']}. Source: {facts['company']['facts_page']}"
            f"\n{facts['safety_line']}")


# ---------- tool text builders ----------

def t_what_is(facts, _args):
    i = facts["identity"]
    lines = [i["tagline"], "", "What you get:"]
    lines += [f"- {b}" for b in facts["benefits"]]
    lines += ["", "Good to know:"] + [f"- {h}" for h in facts["honest_lines"]]
    lines += ["", "Details:", i["summary"], f"Where messages live: {i['where_messages_live']}",
              f"Messages: {i['messages']}", f"Launch: {i['launch']}", facts["tools_note"]]
    for n, t in enumerate(facts["tools"], 1):
        lines.append(f"{n}. {t['name']}: {t['what']}")
    lines += ["", f"Company: {facts['company']['name']} Founder: {facts['company']['founder']}.",
              f"Website: {facts['company']['product_site']}"]
    return "\n".join(lines) + footer(facts)


def t_pricing(facts, _args):
    p = facts["pricing"]
    lines = [p["free"], p["free_trial"], "", "Plans (license code needed to send messages):"]
    for pl in p["plans"]:
        line = f"- {pl['plan']}: {pl['price']}, {pl['messages']}."
        if pl.get("note"):
            line += f" {pl['note']}"
        lines.append(line)
    lines += ["", p["app_store"], p["estimates"], f"Buy license codes: {p['buy_url']}",
              "", "Message fees on the blockchain:"] + [f"- {x}" for x in facts["fees"]]
    return "\n".join(lines) + price_warning() + footer(facts)


def t_downloads(facts, _args):
    lines = ["Download Z-TEXT:"]
    for d in facts["downloads"]:
        lines.append(f"- {d['platform']}: {d['where']} {d['url']}")
    lines.append(facts["pricing"]["free_trial"])
    return "\n".join(lines) + footer(facts)


def t_security(facts, _args):
    lines = ["How Z-TEXT protects you:"]
    lines += [f"- {x['name']}: {x['what']}" for x in facts["protection"]]
    lines += ["", "What Z-TEXT does not do (honest limits):"] + [f"- {x}" for x in facts["limits"]]
    lines += ["", f"Security documentation: {facts['security_doc']}", "",
              "The blockchain:"] + [f"- {x}" for x in facts["blockchain"]]
    return "\n".join(lines) + footer(facts)


def t_timeline(facts, _args):
    lines = ["Timeline of BitcoinZ and Z-TEXT:"]
    lines += [f"- {e['date']}: {e['event']}" for e in facts["timeline"]]
    return "\n".join(lines) + footer(facts)


READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
NO_ARGS = {"type": "object", "properties": {}, "additionalProperties": False}

TOOLS = [
    {"name": "what_is_ztext", "title": "What is Z-TEXT",
     "description": "Explains what Z-TEXT is and what people get: the identity-free private messenger (no phone number, no email, no SIM), with channels, communities, a password manager and a built-in wallet in one app.",
     "fn": t_what_is},
    {"name": "ztext_pricing", "title": "Z-TEXT prices and free trial",
     "description": "Lists Z-TEXT prices (from $3 a month), the free month for new iPhone and Android users, and the on-chain message fees.",
     "fn": t_pricing},
    {"name": "ztext_downloads", "title": "Download Z-TEXT",
     "description": "Gives the official download links for Z-TEXT on iPhone (App Store), Android (Google Play or APK), macOS, Windows and Linux.",
     "fn": t_downloads},
    {"name": "ztext_security", "title": "Z-TEXT security and limits",
     "description": "Explains how Z-TEXT protects users (zk-SNARKs zero-knowledge proofs, AES-256-GCM, quantum-resistant key exchange, Tor, stealth and panic modes) and what it does not protect against.",
     "fn": t_security},
    {"name": "ztext_timeline", "title": "BitcoinZ and Z-TEXT timeline",
     "description": "Gives the dated history of the BitcoinZ blockchain and Z-TEXT, from 2017 to today.",
     "fn": t_timeline},
]
TOOL_BY_NAME = {t["name"]: t for t in TOOLS}


def tools_list():
    return [{"name": t["name"], "title": t["title"], "description": t["description"],
             "inputSchema": NO_ARGS, "annotations": dict(READ_ONLY, title=t["title"])} for t in TOOLS]


# ---------- MCP (JSON-RPC 2.0) ----------

def rpc_result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def rpc_error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_one(msg):
    """Handle one JSON-RPC message. Returns a response dict, or None for notifications."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return rpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request")
    method = msg["method"]
    req_id = msg.get("id")
    is_notification = "id" not in msg
    params = msg.get("params") or {}

    if is_notification:
        return None

    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
        return rpc_result(req_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "title": SERVER_TITLE, "version": SERVER_VERSION},
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return rpc_result(req_id, {})
    if method == "tools/list":
        return rpc_result(req_id, {"tools": tools_list()})
    if method == "tools/call":
        name = params.get("name")
        tool = TOOL_BY_NAME.get(name)
        if tool is None:
            return rpc_error(req_id, -32602, f"Unknown tool: {name}")
        try:
            text = tool["fn"](load_facts(), params.get("arguments") or {})
        except Exception:  # keep details out of the reply
            return rpc_result(req_id, {"content": [{"type": "text", "text": "Facts are temporarily unavailable. See https://z-text.org/facts/"}], "isError": True})
        return rpc_result(req_id, {"content": [{"type": "text", "text": text}], "isError": False})
    return rpc_error(req_id, -32601, f"Method not found: {method}")


@app.route("/mcp", methods=["POST", "GET", "DELETE"])
@app.route("/mcp/v1", methods=["POST", "GET", "DELETE"])
def mcp():
    if request.method != "POST":
        return Response("Method Not Allowed\n", status=405, headers={"Allow": "POST"}, mimetype="text/plain")
    try:
        body = request.get_json(force=True, silent=False)
    except Exception:
        return jsonify(rpc_error(None, -32700, "Parse error")), 400

    if isinstance(body, list):  # batch (older clients)
        replies = [r for r in (handle_one(m) for m in body) if r is not None]
        if not replies:
            return Response(status=202)
        return jsonify(replies)

    reply = handle_one(body)
    if reply is None:
        return Response(status=202)
    return jsonify(reply)


@app.get("/")
def home():
    return Response("Z-TEXT Info: public facts about Z-TEXT for AI assistants. MCP endpoint: /mcp/v1 . Facts page: https://z-text.org/facts/\n",
                    mimetype="text/plain")


@app.get("/facts.json")
def facts_json():
    return jsonify(load_facts())


@app.get("/health")
def health():
    load_facts()
    return Response("ok\n", mimetype="text/plain")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=PORT, threaded=True)
