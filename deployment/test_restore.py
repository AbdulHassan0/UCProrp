"""Run only inside the disposable postgres service in TEST CI."""
import os
import subprocess
import tempfile
from pathlib import Path
import psycopg
from cryptography.fernet import Fernet
from document_vault import DocumentVault

if os.environ.get("PGDATABASE") != "test_procovery":
    raise SystemExit("Disposable TEST database required")

with tempfile.TemporaryDirectory() as directory:
    key = Path(directory)/"TEST-key"
    key.write_bytes(Fernet.generate_key())
    key.chmod(0o600)
    with psycopg.connect("") as conn:
        vault = DocumentVault(conn,key)
        reference = vault.put(b"TEST private document")
    archive = Path(directory)/"TEST-backup"
    subprocess.run(["pg_dump","--format=custom","-f",str(archive)],check=True)
    subprocess.run(["createdb","test_procovery_restored"],check=True)
    subprocess.run(["pg_restore","--exit-on-error","-d","test_procovery_restored",str(archive)],check=True)
    with psycopg.connect(dbname="test_procovery_restored") as conn:
        assert DocumentVault(conn,key).get(reference)==b"TEST private document"
        raw = conn.execute("SELECT content FROM private_documents").fetchone()[0]
        assert b"TEST private document" not in bytes(raw)
    print("TEST PostgreSQL dump restored to separate database; encrypted document recovered with separate key")
