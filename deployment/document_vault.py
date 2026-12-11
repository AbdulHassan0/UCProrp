"""Store authenticated ciphertext in Postgres using a separately provisioned Fernet key."""
import uuid
from pathlib import Path
from cryptography.fernet import Fernet


class DocumentVault:
    def __init__(self, connection, key_file):
        self.connection = connection
        self.cipher = Fernet(Path(key_file).read_bytes().strip())
        connection.execute("CREATE TABLE IF NOT EXISTS private_documents (id uuid PRIMARY KEY, content bytea NOT NULL)")

    def put(self, content):
        reference = uuid.uuid4()
        self.connection.execute("INSERT INTO private_documents VALUES (%s,%s)",
                                (reference, self.cipher.encrypt(content)))
        return reference

    def get(self, reference):
        row = self.connection.execute("SELECT content FROM private_documents WHERE id=%s",(reference,)).fetchone()
        if row is None:
            raise KeyError("Unknown document reference")
        return self.cipher.decrypt(bytes(row[0]))
