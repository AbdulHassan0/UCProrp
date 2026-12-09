"""Private duplicate detection and durable reservations for outbound case actions."""
import fcntl
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
import unicodedata

STEPS = frozenset({"outreach", "agreement", "claim_submission", "invoice"})
REPO = Path(__file__).resolve().parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    case_key TEXT PRIMARY KEY,
    property_key TEXT NOT NULL UNIQUE,
    owner_key TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS operations (
    case_key TEXT NOT NULL REFERENCES cases(case_key),
    step TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    payload_key TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0 CHECK(completed IN (0,1)),
    PRIMARY KEY(case_key, step)
);
"""


class PendingOperation(RuntimeError):
    """An earlier caller reserved the operation. Reconcile before any new attempt."""


def normalized(value):
    if not isinstance(value, str):
        raise ValueError("A nonempty identifier is required")
    value = " ".join(unicodedata.normalize("NFKC", value).casefold().split())
    if not value or len(value) > 300:
        raise ValueError("A nonempty identifier of at most 300 characters is required")
    return value


class PrivateLedger:
    def __init__(self, directory):
        directory = Path(directory).expanduser().resolve()
        if directory.is_relative_to(REPO):
            raise ValueError("Use a dedicated private directory outside the repository")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        if directory.stat().st_mode & 0o077 or directory.stat().st_uid != os.getuid():
            raise ValueError("The ledger directory must be operator-owned and mode 0700")

        # Serializes key and database creation, including first starts in separate workers.
        lock_fd = os.open(directory / "ledger.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            self.database = directory / "ledger.sqlite3"
            key_file = directory / "ledger.key"
            if self.database.is_symlink() or key_file.is_symlink():
                raise ValueError("Ledger paths must be local regular files")
            if self.database.exists() != key_file.exists():
                raise ValueError("Restore the matching ledger database and secret")
            if not key_file.exists():
                with os.fdopen(os.open(key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
                    stream.write(secrets.token_bytes(32))
                    stream.flush()
                    os.fsync(stream.fileno())
                os.close(os.open(self.database, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600))
            self.secret = key_file.read_bytes()
            if len(self.secret) != 32:
                raise ValueError("Invalid ledger secret")
            connection = self.connect()
            try:
                connection.executescript(SCHEMA)
                # A restored database paired with a different key must fail closed.
                connection.execute("CREATE TABLE IF NOT EXISTS identity (marker TEXT PRIMARY KEY)")
                expected = self.digest("ledger-identity")
                with connection:
                    stored = connection.execute("SELECT marker FROM identity").fetchone()
                    if stored is None:
                        connection.execute("INSERT INTO identity VALUES(?)", (expected,))
                    elif not hmac.compare_digest(stored[0], expected):
                        raise ValueError("Restore the matching ledger database and secret")
            finally:
                connection.close()
        finally:
            os.close(lock_fd)

    def connect(self):
        connection = sqlite3.connect(self.database, timeout=20)
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    def digest(self, purpose, *values):
        body = json.dumps([purpose, *values], ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode()
        return hmac.new(self.secret, body, hashlib.sha256).hexdigest()

    def enroll(self, property_id, owner_name):
        property_id = normalized(property_id)
        if property_id.isascii() and property_id.isdigit():
            property_id = property_id.lstrip("0") or "0"
        owner = normalized(owner_name)
        case = self.digest("case", property_id, owner)
        prop = self.digest("property", property_id)
        party = self.digest("owner", owner)
        connection = self.connect()
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                matches = connection.execute(
                    "SELECT case_key,property_key,owner_key FROM cases WHERE property_key=? OR owner_key=?",
                    (prop, party),
                ).fetchall()
                existing = any(row[0] == case for row in matches)
                if not matches:
                    connection.execute("INSERT INTO cases VALUES(?,?,?)", (case, prop, party))
                return {
                    "case_key": case if existing or not matches else None,
                    "duplicate_property": any(row[1] == prop for row in matches),
                    "duplicate_owner": any(row[2] == party for row in matches),
                    "existing": existing,
                }
        finally:
            connection.close()

    def record_step(self, case_key, step, payload):
        """Record an isolated TEST operation without transport."""
        return self.dispatch(case_key, step, payload, lambda key: None, mode="test")

    def dispatch(self, case_key, step, payload, deliver, *, mode="provider"):
        """Reserve before calling deliver(key). Ambiguous outcomes stay blocked.

        Authorization and the production/sandbox boundary belong to the calling
        workflow. This method provides deduplication and does not imply approval.
        """
        if step not in STEPS:
            raise ValueError("Unknown outbound step")
        key = self.digest("outbound", case_key, step)
        payload_key = self.digest("payload", mode, payload)
        receipt = {"idempotency_key": key, "step": step, "completed": True}
        connection = self.connect()
        try:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                if connection.execute("SELECT 1 FROM cases WHERE case_key=?", (case_key,)).fetchone() is None:
                    raise ValueError("A registered case is required")
                prior = connection.execute(
                    "SELECT completed,payload_key FROM operations WHERE case_key=? AND step=?",
                    (case_key, step),
                ).fetchone()
                if prior:
                    if prior[1] != payload_key:
                        raise ValueError("Conflicting payload for an existing outbound operation")
                    if prior[0]:
                        return receipt
                    raise PendingOperation("Prior outcome is unknown; reconcile before retry")
                connection.execute(
                    "INSERT INTO operations(case_key,step,idempotency_key,payload_key) VALUES(?,?,?,?)",
                    (case_key, step, key, payload_key),
                )
            deliver(key)
            with connection:
                connection.execute("UPDATE operations SET completed=1 WHERE idempotency_key=?", (key,))
            return receipt
        finally:
            connection.close()
