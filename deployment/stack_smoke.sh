#!/usr/bin/env bash
set -euo pipefail
umask 077
test "${GITHUB_ACTIONS:-}" = true
root=$(mktemp -d)
export PG_PASSWORD_FILE="$root/pg-pass" OPERATOR_PASSWORD_FILE="$root/operator-pass" DOCUMENT_KEY_FILE="$root/vault-key"
export PROCOVERY_STATE_DIR="$root/state" PRODUCTION_ACTIVATION=false
compose=(docker compose -f deployment/compose.yml)
cleanup() {
  "${compose[@]}" down --volumes >/dev/null
  sudo rm -rf -- "$root"
}
trap cleanup EXIT
openssl rand -hex 32 > "$PG_PASSWORD_FILE"
openssl rand -hex 32 > "$OPERATOR_PASSWORD_FILE"
openssl rand 32 | openssl base64 -A | tr '/+' '_-' > "$DOCUMENT_KEY_FILE"
mkdir "$PROCOVERY_STATE_DIR"
sudo chown 10001 "$PROCOVERY_STATE_DIR" "$OPERATOR_PASSWORD_FILE" "$DOCUMENT_KEY_FILE"
# Both operator and postgres need to read this shared ephemeral TEST secret.
chmod 0444 "$PG_PASSWORD_FILE"
"${compose[@]}" up -d --build --wait
for attempt in {1..30}; do
  status=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8765/desk || true)
  [[ "$status" == 401 ]] && break
  sleep 1
done
if [[ "$status" != 401 ]]; then
  printf 'TEST stack readiness failed: HTTP %s\n' "$status"
  "${compose[@]}" ps --format json | python -c 'import sys,json; rows=[json.loads(x) for x in sys.stdin if x.strip()]; print([(x.get("Service"),x.get("State"),x.get("ExitCode")) for x in rows])' || true
  exit 1
fi
sudo cat "$OPERATOR_PASSWORD_FILE" | python -c '
import base64,sys,urllib.request
auth=base64.b64encode(b"operator:"+sys.stdin.buffer.read().strip()).decode()
req=urllib.request.Request("http://127.0.0.1:8765/api/desk",headers={"Authorization":"Basic "+auth})
with urllib.request.urlopen(req) as r:
    assert r.status==200
    assert b"approvals_needed" in r.read()
for path, needle in [("/phase2",b"TEST"),("/phase2.js",b"phase2"),("/api/phase2/summary",b"production_activation")]:
    req=urllib.request.Request("http://127.0.0.1:8765"+path,headers={"Authorization":"Basic "+auth})
    with urllib.request.urlopen(req) as r:
        assert r.status==200 and needle in r.read()
'
echo "TEST private Compose deployment: unauthenticated 401; authenticated desk returned live briefing"
