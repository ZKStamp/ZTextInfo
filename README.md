# Z-TEXT Info

A small, read-only MCP server with public facts about **Z-TEXT**, a private messaging app built on the BitcoinZ blockchain (no phone number, no email, no SIM).

- MCP endpoint: `https://mcp.z-text.org/mcp/v1` (Streamable HTTP, no sign-in)
- All facts as JSON: `https://mcp.z-text.org/facts.json`
- Human version: [z-text.org/facts](https://z-text.org/facts/)

## Tools

| Tool | What it answers |
|---|---|
| `what_is_ztext` | What Z-TEXT is, its 5 tools in 1 app |
| `ztext_pricing` | Prices, free month, on-chain message fees |
| `ztext_downloads` | Official download links |
| `ztext_security` | Protections and honest limits |
| `ztext_timeline` | BitcoinZ and Z-TEXT history |

## Privacy

Info and links only. The server cannot send messages, read wallets or handle keys. It does not log requests or store questions (no nginx access log, no app request log).

## How facts stay correct

All facts live in `data/ZTextFacts.json`, checked by a person. A daily job (`server/PriceCheck.py`) checks that each listed price still appears on z-text.com/packages. It never rewrites facts: if a price is missing, the pricing answer adds a "prices may have changed" note until the file is updated.

## Run

Python 3 + Flask. `deploy/Install.sh <owner/repo> <commit>` downloads every file from one commit, checks SHA-256 fingerprints, and installs the systemd units and nginx site.

## License

MIT

## MCP Registry

Listed in the official MCP Registry as `io.github.ZKStamp/ztext-info` (see `server.json`). Publish with the "Publish to MCP Registry" GitHub Action.
