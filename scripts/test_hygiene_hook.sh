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
exec docker run --rm --network none -v "$PWD:/repo:ro" -w /repo -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/repo ghcr.io/gitleaks/gitleaks:v8.24.3 "$@" --config /repo/.gitleaks.toml
SH
chmod +x "$tmp/bin/gitleaks" "$tmp/repo/.githooks/pre-commit"
export PATH="$tmp/bin:$PATH"
cd "$tmp/repo"
git init -q
git config user.name "TEST"
git config user.email "TEST@example.com"
git config core.hooksPath .githooks
cat > .gitleaks.toml <<'TOML'
[extend]
useDefault = true
[[rules]]
id = "procovery-test-canary"
description = "Disposable TEST detector canary"
regex = '''PROCO_TEST_SECRET_[A-Z0-9]{24}'''
TOML
printf 'TEST clean fixture\n' > TEST.txt
git add TEST.txt
git commit -qm 'TEST clean' >"$tmp/clean.log" 2>&1
before=$(git rev-parse HEAD)
# Construct a known detector-shaped TEST-only token in memory; never log it.
python3 -c 'from pathlib import Path; Path("TEST.txt").write_text("TEST "+("PROCO_"+"TEST_SECRET_")+"0123456789ABCDEFGHIJKLMN"+"\n")'
git add TEST.txt
set +e
gitleaks git --staged --redact=100 --no-banner --exit-code=42 >"$tmp/detector.log" 2>&1
rc=$?
set -e
test "$rc" = 42 || { echo "TEST detector positive control failed"; exit 1; }
if git commit -qm 'TEST must block' >"$tmp/blocked.log" 2>&1; then
  echo 'TEST secret unexpectedly committed'; exit 1
fi
grep -q 'Gitleaks blocked commit' "$tmp/blocked.log"
test "$before" = "$(git rev-parse HEAD)"
echo 'TEST native pre-commit: clean commit accepted; detector-shaped TEST secret blocked; HEAD unchanged'
