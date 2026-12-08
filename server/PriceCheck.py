"""Daily price check for the Z-TEXT Info server.

Reads z-text.com/packages and checks that every price in ZTextFacts.json still
appears on the page. It never rewrites the facts: if a price is missing, the
server adds a short "prices may have changed" note to the pricing answer until
the facts file is updated. If the page can't be read, the last result is kept.
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

FACTS_FILE = os.environ.get("ZTEXTINFO_FACTS", "/opt/ztextinfo/data/ZTextFacts.json")
STATUS_FILE = os.environ.get("ZTEXTINFO_STATUS", "/var/lib/ztextinfo/PriceStatus.json")
URL = "https://z-text.com/packages"


def main():
    with open(FACTS_FILE, encoding="utf-8") as f:
        facts = json.load(f)
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "ZTextInfoPriceCheck/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            page = r.read().decode("utf-8", "replace")
    except Exception as e:
        print(f"Could not read {URL}: {e}. Keeping last status.")
        return 0

    missing = [p["check"] for p in facts["pricing"]["plans"] if p.get("check") and p["check"] not in page]
    status = {
        "ok": not missing,
        "missing": missing,
        "facts_checked": facts["checked"],
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    }
    os.makedirs(os.path.dirname(STATUS_FILE), exist_ok=True)
    tmp = STATUS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(status, f)
    os.replace(tmp, STATUS_FILE)
    print("Prices OK" if not missing else f"Prices changed? Missing on page: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
