#!/usr/bin/env bash
# Z-TEXT Info server installer. Run as root on the server:
#   bash Install.sh <github-owner/repo> <commit>
# Downloads every file from that exact commit, checks its SHA-256 fingerprint,
# then installs. Stops at the first problem and changes nothing in that case.
set -euo pipefail
REPO="${1:?usage: bash Install.sh owner/repo commit}"
COMMIT="${2:?usage: bash Install.sh owner/repo commit}"
STAMP=$(date +%Y%m%d%H%M%S)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

cat > "$WORK/SHA256SUMS" <<'SUMS'
9b8b0f2390a370b11d8efda26c66c1e017420d3c3d6682b8ecabfa0452ad512c  server/ZTextInfoServer.py
1e62f5ac1903bb906696153edba836ad32c3eea4b0a0af4e0424910c179ebb62  server/PriceCheck.py
d4cd31dc2d51fcbbbfd3ad3bc10f5ff533b1b768aa2043a3f270e4bc24210881  data/ZTextFacts.json
66964baf0d685db28d1020dafd00b4e2ff5a73d5580ddbe9267f6a99b84702c5  deploy/llms.txt
4c7c0c049bb237c9361769a9f92b886558da667a8e0e41c67811cfbd2996bf65  deploy/nginx/ztextinfo.conf
d420506afee1af5ed88b419403f3a222afc28a4295482a59a39f3c4e04f28d75  deploy/systemd/ZTextInfo.service
693ae56c28ce2f8a29b92b9af99dea300145e23b5a16fa9fd4f0ddf25e8723c3  deploy/systemd/ZTextInfoPriceCheck.service
a465c0cbf4c53866c0a5c30780cb476205c00ecbb4a876171b4d4334bffa084b  deploy/systemd/ZTextInfoPriceCheck.timer
SUMS

echo "== 1/6 Download and check files"
while read -r sum path; do
  mkdir -p "$WORK/files/$(dirname "$path")"
  curl -fsSL -m 30 -o "$WORK/files/$path" "https://raw.githubusercontent.com/$REPO/$COMMIT/$path"
done < "$WORK/SHA256SUMS"
( cd "$WORK/files" && sha256sum -c --quiet "$WORK/SHA256SUMS" ) || { echo "STOP: a file does not match its fingerprint. Nothing installed."; exit 1; }
echo "   all fingerprints OK"

echo "== 2/6 Python Flask"
python3 -c "import flask" 2>/dev/null || apt-get install -y python3-flask
python3 -c "import flask; print('   Flask', flask.__version__)"

echo "== 3/6 Service user and files"
id ztextinfo >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin ztextinfo
if [ -d /opt/ztextinfo ]; then mv /opt/ztextinfo "/opt/ztextinfo.backup.$STAMP"; echo "   old version kept in /opt/ztextinfo.backup.$STAMP"; fi
mkdir -p /opt/ztextinfo
cp -r "$WORK/files/." /opt/ztextinfo/
chown -R root:root /opt/ztextinfo
chmod -R a+rX /opt/ztextinfo
mkdir -p /var/www/ztextinfo/.well-known

echo "== 4/6 systemd"
cp /opt/ztextinfo/deploy/systemd/ZTextInfo.service /opt/ztextinfo/deploy/systemd/ZTextInfoPriceCheck.service /opt/ztextinfo/deploy/systemd/ZTextInfoPriceCheck.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ZTextInfo.service ZTextInfoPriceCheck.timer >/dev/null 2>&1
systemctl restart ZTextInfo.service

echo "== 5/6 nginx"
SITE=/etc/nginx/sites-available/ztextinfo
if [ -f "$SITE" ] && grep -q ssl_certificate "$SITE"; then
  echo "   site already has HTTPS: kept as is"
else
  [ -f "$SITE" ] && cp "$SITE" "/root/ZTextInfoNginxBackup$STAMP.conf"
  cp /opt/ztextinfo/deploy/nginx/ztextinfo.conf "$SITE"
  ln -sf "$SITE" /etc/nginx/sites-enabled/ztextinfo
fi
nginx -t 2>&1 | tail -1
systemctl reload nginx

echo "== 6/6 Tests"
sleep 2
systemctl start ZTextInfoPriceCheck.service || true
if curl -fsS -m 10 http://127.0.0.1:5200/health >/dev/null; then echo "   server: OK"; else echo "   server: FAIL"; fi
curl -fsS -m 10 -H "Host: mcp.z-text.org" -H "Content-Type: application/json" -X POST http://127.0.0.1/mcp/v1 \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | grep -q what_is_ztext && echo "   nginx + MCP: OK" || echo "   nginx + MCP: FAIL"
cat /var/lib/ztextinfo/PriceStatus.json 2>/dev/null && echo
echo "ALL DONE"
