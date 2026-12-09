"""Compare two complete $500+ SCO archive snapshots; emit aggregate counts only."""
import argparse
import csv
import hashlib
import hmac
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from california_source import ARCHIVE, column, csv_input, norm, official_archive


def fingerprint(key, domain, value):
    return hmac.digest(key, domain + b"\0" + value, "sha256")


def snapshot(archive, db, key):
    db.execute("CREATE TABLE listing (id BLOB, row_digest BLOB, PRIMARY KEY(id,row_digest)) WITHOUT ROWID")
    db.execute("CREATE TABLE metadata (version INTEGER, scope TEXT, schema_digest BLOB, key_check BLOB)")
    from hygiene_gate import require_operational_data
    require_operational_data()
    with csv_input(archive) as stream:
        rows = iter(stream) if Path(archive).suffix.lower() == ".zip" else csv.reader(stream, strict=True)
        headers = [norm(name) for name in next(rows, [])]
        if not headers or "" in headers or len(set(headers)) != len(headers):
            raise ValueError("Missing or ambiguous headers")
        id_column = column(headers, None, {"PROPERTYID", "PROPERTYIDNUMBER", "PROPID"})
        column(headers, None, {"CURRENTCASHBALANCE"})
        property_index = headers.index(id_column)
        order = sorted(range(len(headers)), key=headers.__getitem__)
        schema_digest = hashlib.sha256(json.dumps(sorted(headers)).encode()).digest()
        db.execute("INSERT INTO metadata VALUES (1,?,?,?)",
                   (ARCHIVE, schema_digest, fingerprint(key, b"check", b"SCO refresh v1")))
        scanned = 0
        for row in rows:
            if len(row) != len(headers):
                raise ValueError("Unexpected archive row width")
            identifier = row[property_index].strip()
            if not identifier.isascii() or not identifier.isdecimal() or len(identifier) > 32:
                raise ValueError("Invalid property ID")
            identifier = identifier.lstrip("0") or "0"
            row[property_index] = identifier
            payload = json.dumps([row[i] for i in order], ensure_ascii=False, separators=(",", ":")).encode()
            db.execute("INSERT OR IGNORE INTO listing VALUES (?,?)",
                       (fingerprint(key, b"property", identifier.encode()), fingerprint(key, b"row", payload)))
            scanned += 1
        if not scanned:
            raise ValueError("Empty archive")


def refresh(archive, previous, output, key):
    from hygiene_gate import require_operational_data
    require_operational_data()
    """Publish a new snapshot only after parsing and comparing successfully."""
    if len(key) < 32:
        raise ValueError("Supply a private refresh secret of at least 32 bytes")
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError("Snapshot output already exists")
    previous = Path(previous).resolve(strict=True) if previous else None
    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "snapshot.sqlite"
        db = sqlite3.connect(staged.resolve().as_uri(), uri=True)
        try:
            with db:
                snapshot(archive, db, key)
                current = db.execute("SELECT count(DISTINCT id) FROM listing").fetchone()[0]
                report = {"source": ARCHIVE, "scope": "California $500+ archive",
                          "checked_at": datetime.now(timezone.utc).isoformat(), "listings": current,
                          "mode": "baseline", "new": "unknown", "changed": "unknown", "removed": "unknown"}
                if previous is not None:
                    db.execute("ATTACH DATABASE ? AS before", (previous.as_uri() + "?mode=ro",))
                    if db.execute("SELECT * FROM before.metadata").fetchall() != db.execute("SELECT * FROM main.metadata").fetchall():
                        raise ValueError("Previous scope, version, schema or private key differs")
                    new = db.execute("SELECT count(*) FROM (SELECT id FROM main.listing EXCEPT SELECT id FROM before.listing)").fetchone()[0]
                    removed = db.execute("SELECT count(*) FROM (SELECT id FROM before.listing EXCEPT SELECT id FROM main.listing)").fetchone()[0]
                    # Either side can lose one of several owner rows while retaining the same ID.
                    changed = db.execute("""
                        WITH additions AS (SELECT * FROM main.listing EXCEPT SELECT * FROM before.listing),
                             losses AS (SELECT * FROM before.listing EXCEPT SELECT * FROM main.listing)
                        SELECT count(*) FROM (
                          SELECT id FROM additions WHERE EXISTS (SELECT 1 FROM before.listing b WHERE b.id=additions.id)
                          UNION
                          SELECT id FROM losses WHERE EXISTS (SELECT 1 FROM main.listing m WHERE m.id=losses.id)
                        )
                    """).fetchone()[0]
                    report.update(mode="diff", new=new, changed=changed, removed=removed)
        finally:
            db.close()
        staged.chmod(0o600)
        os.link(staged, output)
    return report


def require_refresh_secret():
    value=os.environ.get("SCO_REFRESH_SECRET","")
    if len(value)<32:raise ValueError("Configure SCO_REFRESH_SECRET before the first run; no archive accessed.")
    return value.encode()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous")
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    try:
        key=require_refresh_secret()
    except ValueError as exc:
        parser.error(str(exc))
    try:
        from hygiene_gate import require_operational_data
        require_operational_data()
        with official_archive() as archive:
            report = refresh(archive, args.previous, args.snapshot, key)
        with open(args.report, "x", encoding="utf-8") as out:
            json.dump(report, out, indent=2)
        print(json.dumps(report))
    except Exception as exc:
        # Raw parse or network errors can expose listing values.
        print(f"SCO refresh failed ({type(exc).__name__}); baseline not promoted", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
