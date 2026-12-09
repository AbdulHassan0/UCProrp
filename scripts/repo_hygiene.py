#!/usr/bin/env python3
"""Candidate-only repository hygiene scan. Never print filenames or matched values."""
import argparse
import collections
import re
import subprocess
import sys

EMAIL = re.compile(rb"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
RESERVED = re.compile(rb"@(?:example\.(?:com|org|net)|[\w.-]+\.(?:test|invalid|localhost)|test\.example)$", re.I)
NAME = re.compile(rb"""(?i)(?:['"])?(?:owner_name|ownerName|claimant_name|full_name|first_name|last_name|contact_name|company|owner|claimant)(?:['"])?\s*[:=]\s*['"]([^'"\r\n]{2,160})['"]""")
TEST = re.compile(rb"\b(?:TEST|synthetic|fictional|example|placeholder|redacted|unknown)\b", re.I)
ID = re.compile(rb"(?<!\d)(?:\d{3}-\d{2}-\d{4}|\d{2}-\d{7})(?!\d)")
ID_CONTEXT = re.compile(rb"(?i)\b(?:ssn|tin|ein|taxpayer_id)\s*['\"]?\s*[:=]\s*['\"]?\d{9}(?!\d)")
PRIVATE = re.compile(rb"(?i)(?:^|/)(?:private_data|private_reports|private|private_ledger|ledger|ledgers|labeled_sets|labeled_data|secrets|backups)(?:/|$)|(?:^|/)\.env(?:\.[^/]+)?$|(?:^|/)[^/]*(?:ledger|labeled_set)[^/]*\.(?:csv|jsonl?|sqlite3?|db|parquet)$|\.(?:sqlite3?|db|eml|xlsx|parquet|zip|gpg)$")
ENV_TEMPLATE = re.compile(rb"(?:^|/)\.env\.(?:example|sample|template|test)$", re.I)

def git(*args):
    return subprocess.run(["git", *args], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True).stdout

def content_counts(raw, counts):
    counts["email_candidates"] += sum(not RESERVED.search(m.group()) for m in EMAIL.finditer(raw))
    counts["ssn_tin_candidates"] += len(ID.findall(raw)) + len(ID_CONTEXT.findall(raw))
    counts["unlabeled_structured_name_candidates"] += sum(not TEST.search(m.group(1)) for m in NAME.finditer(raw))
    if b"\x00" in raw:
        counts["binary_blobs_needing_review"] += 1

def path_counts(paths, counts):
    counts["private_path_candidates"] += sum(bool(PRIVATE.search(p)) and not ENV_TEMPLATE.search(p) for p in set(paths) if p)

def history(counts):
    objects = git("rev-list", "--objects", "--all", "--no-object-names").splitlines()
    paths = git("log", "--all", "--full-history", "--root", "--format=", "--name-only", "-z").split(b"\x00")
    path_counts([p.strip(b"\n") for p in paths], counts)
    counts["reachable_commits"] = int(git("rev-list", "--all", "--count"))
    for oid in set(objects):
        sha = oid.decode("ascii")
        if git("cat-file", "-t", sha).strip() != b"blob":
            continue
        counts["blobs_scanned"] += 1
        content_counts(git("cat-file", "blob", sha), counts)
    content_counts(git("log", "--all", "--format=%B"), counts)
    # Git attribution is distinct from claimant data. Do not print identities.
    meta = set(git("log", "--all", "--format=%an%x00%ae%x00%cn%x00%ce").splitlines())
    counts["distinct_git_attribution_tuples"] = len(meta)

def staged(counts):
    paths = git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split(b"\x00")
    path_counts(paths, counts)
    for path in paths:
        if not path:
            continue
        counts["blobs_scanned"] += 1
        content_counts(git("show", ":" + path.decode("utf-8", "surrogateescape")), counts)

def self_test():
    counts = collections.Counter()
    content_counts(b'owner_name: "TEST EXAMPLE"\nowner_name: "UNLABELED SYNTHETIC-FREE FIXTURE"'.replace(b"SYNTHETIC-FREE ", b""), counts)
    content_counts(b"TEST@" + b"example.com\nTEST@" + b"nonreserved.invalid\nTEST@" + b"domain.edu", counts)
    content_counts(b"123" + b"-45-" + b"6789", counts)
    path_counts([b"private_data/TEST.sqlite", b".env.example", b"private_ledger.py"], counts)
    assert counts["unlabeled_structured_name_candidates"] == 1
    assert counts["email_candidates"] == 1
    assert counts["ssn_tin_candidates"] == 1
    assert counts["private_path_candidates"] == 1
    print("TEST scanner self-check passed (4 assertions)")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["history", "staged", "self-test"])
    args = parser.parse_args()
    if args.mode == "self-test":
        self_test()
        return 0
    counts = collections.Counter()
    try:
        (history if args.mode == "history" else staged)(counts)
    except Exception:
        print("Hygiene scan incomplete; inspect privately.")
        return 2
    keys = ["email_candidates", "ssn_tin_candidates",
            "unlabeled_structured_name_candidates", "private_path_candidates",
            "binary_blobs_needing_review"]
    for key in ["reachable_commits", "blobs_scanned", "distinct_git_attribution_tuples", *keys]:
        print(f"{key}={counts[key]}")
    return 1 if any(counts[k] for k in keys) else 0

if __name__ == "__main__":
    sys.exit(main())
