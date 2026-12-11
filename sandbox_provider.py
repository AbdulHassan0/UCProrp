"""Private Maildir sandbox. Only reserved TEST recipients can receive messages."""
import mailbox
import re
import sqlite3
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path


class SandboxProvider:
    def __init__(self, ledger):
        self.ledger = ledger
        root = Path(ledger.database).parent
        self.outbox = mailbox.Maildir(root / "TEST-delivery")
        self.inbox = mailbox.Maildir(root / "TEST-responses")
        self.db = root / "TEST-mail.sqlite3"
        with sqlite3.connect(self.db) as c:
            c.executescript("""
                CREATE TABLE IF NOT EXISTS sent (message TEXT PRIMARY KEY, recipient TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (message TEXT PRIMARY KEY, kind TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS suppression (recipient TEXT PRIMARY KEY);
            """)

    def send(self, case, recipient, body):
        return self.ledger.dispatch(
            case,"outreach",{"to":recipient,"body":body},
            lambda key: self.capture(key,recipient,body),mode="sandbox"
        )

    def capture(self, key, recipient, body):
        if not re.fullmatch(r"[a-f0-9]{64}",key):
            raise ValueError("A ledger idempotency key is required")
        recipient = recipient.strip().lower()
        if not re.fullmatch(r"[a-z0-9._-]+@test-[a-z0-9-]+\.example", recipient) or not body.startswith("TEST "):
            raise ValueError("TEST mailbox and TEST content required")

        with sqlite3.connect(self.db) as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM suppression WHERE recipient=?", (recipient,)).fetchone():
                raise ValueError("Recipient suppressed")
            message = EmailMessage()
            message["Subject"] = "TEST requested information"
            message["From"] = "review@test-procovery.example"
            message["To"] = recipient
            message["Message-ID"] = f"<{key}@test-procovery.example>"
            message.set_content(body)
            prior = c.execute("SELECT recipient FROM sent WHERE message=?", (message["Message-ID"],)).fetchone()
            if prior is not None:
                if prior[0] != recipient:
                    raise ValueError("Conflicting TEST recipient")
                return
            self.outbox.add(message)
            c.execute("INSERT INTO sent VALUES(?,?)", (message["Message-ID"], recipient))

    def sync(self):
        for entry in self.inbox.iterkeys():
            msg = self.inbox[entry]
            with sqlite3.connect(self.db) as c:
                c.execute("BEGIN IMMEDIATE")
                previous = c.execute("SELECT recipient FROM sent WHERE message=?", (msg["In-Reply-To"],)).fetchone()
                sender = parseaddr(msg.get("From",""))[1].lower()
                if not previous or not msg["Message-ID"] or msg.is_multipart():
                    continue
                body = msg.get_payload().strip().casefold()
                if sender == "postmaster@test-procovery.example" and body == "test bounce":
                    kind = "bounce"
                elif sender == previous[0]:
                    kind = "opt-out" if body in {"test opt-out","unsubscribe","stop","opt-out"} else "reply"
                else:
                    continue
                c.execute("INSERT OR IGNORE INTO events VALUES(?,?)", (msg["Message-ID"],kind))
                if kind in ("opt-out","bounce"):
                    c.execute("INSERT OR IGNORE INTO suppression VALUES(?)",previous)
            self.inbox.discard(entry)
