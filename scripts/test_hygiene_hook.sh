#!/usr/bin/env bash
set -euo pipefail
root="$PWD"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/repo/scripts" "$tmp/repo/.githooks"
cp "$root/scripts/repo_hygiene.py" "$tmp/repo/scripts/"
cp "$root/.githooks/pre-commit" "$tmp/repo/.githooks/"
cat > "$tmp/bin/gitleaks" <<'SH'
#!/bin/sh
exec docker run --rm --network none -v "$PWD:/repo:ro" -w /repo -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo ghcr.io/gitleaks/gitleaks:v8.24.3 "$@"
SH
chmod +x "$tmp/bin/gitleaks" "$tmp/repo/.githooks/pre-commit"
export PATH="$tmp/bin:$PATH"
cd "$tmp/repo"
git init -q
git config user.name "TEST"
git config user.email "TEST@example.com"
git config core.hooksPath .githooks
printf 'TEST clean fixture\n' > TEST.txt
git add TEST.txt
git commit -qm 'TEST clean' >"$tmp/clean.log" 2>&1
before=$(git rev-parse HEAD)
# Construct a known detector-shaped TEST-only token in memory; never log it.
python3 -c 'from pathlib import Path; Path("TEST.txt").write_text("TEST "+("gh"+"p_")+"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"+"\n")'
git add TEST.txt
if git commit -qm 'TEST must block' >"$tmp/blocked.log" 2>&1; then
  echo 'TEST secret unexpectedly committed'; exit 1
fi
grep -q 'Gitleaks blocked commit' "$tmp/blocked.log"
test "$before" = "$(git rev-parse HEAD)"
echo 'TEST native pre-commit: clean commit accepted; detector-shaped TEST secret blocked; HEAD unchanged'
