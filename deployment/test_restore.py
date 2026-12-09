"""Disposable TEST restore drill; no production credentials, archive records, or delivery."""
import base64
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from contextlib import closing
import psycopg
from cryptography.fernet import Fernet, InvalidToken
from document_vault import DocumentVault
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backup_local import copy_database
from private_ledger import PrivateLedger
from synthetic_case import run_test_case, OWNER, PROPERTY
from pilot_store import PilotStore
from phase2_desk import Phase2Desk
from private_server import make_server

def counts(path):
    with closing(sqlite3.connect(path)) as c:
        assert c.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        return {t:c.execute('SELECT count(*) FROM "'+t.replace('"','""')+'"').fetchone()[0] for t in tables}

def ledger_copy(src,dst):
    with closing(sqlite3.connect(src)) as a, closing(sqlite3.connect(dst)) as b:
        a.backup(b)
    dst.chmod(0o600)

def private_write(path,data):
    path.write_bytes(data)
    path.chmod(0o600)

def must_refuse(fn,exc):
    try:fn()
    except exc:return
    raise AssertionError("Negative TEST control unexpectedly accepted")

def main():
    if os.environ.get("PGDATABASE")!="test_procovery" or os.environ.get("PRODUCTION_ACTIVATION","false")!="false":
        raise SystemExit("Disposable TEST database and disabled production required")
    with tempfile.TemporaryDirectory(prefix="TEST-restore-") as directory:
        root=Path(directory)
        src=root/"source"; backup=root/"backup"; restored=root/"restore"; keys=root/"key-custody"
        for d in (src,backup,restored,keys):d.mkdir(mode=0o700)
        operator=src/"operator.sqlite3"
        events=[]
        run_test_case(operator,lambda step,payload:events.append(step))
        assert len(events)==4
        desk=Phase2Desk(PilotStore(operator));desk.seed()
        original_summary=desk.summary()
        assert original_summary["total"]==1800
        ledger=PrivateLedger(src/"TEST-private-ledger")
        identity=ledger.enroll(PROPERTY,OWNER)
        assert identity["existing"]
        doc_key=keys/"TEST-document.key"
        private_write(doc_key,Fernet.generate_key())
        private_write(keys/"TEST-ledger.key",(src/"TEST-private-ledger"/"ledger.key").read_bytes())
        documents=[b"TEST private document one",b"TEST private document two"]
        with psycopg.connect("") as conn:
            vault=DocumentVault(conn,doc_key)
            refs=[vault.put(d) for d in documents]
            doc_count=conn.execute("SELECT count(*) FROM private_documents").fetchone()[0]
        # No writers active: take coordinated copies. Keys remain outside backup directory.
        expected_operator=counts(operator);expected_ledger=counts(ledger.database)
        copy_database(operator,backup/"operator.sqlite3")
        ledger_copy(ledger.database,backup/"ledger.sqlite3")
        archive=backup/"TEST-postgres.dump"
        subprocess.run(["pg_dump","--format=custom","-f",str(archive)],check=True)
        archive.chmod(0o600)
        assert not any(p.suffix==".key" for p in backup.iterdir())
        # Restore into independent state paths and a separate database.
        copy_database(backup/"operator.sqlite3",restored/"operator.sqlite3")
        restored_ledger=restored/"TEST-private-ledger";restored_ledger.mkdir(mode=0o700)
        ledger_copy(backup/"ledger.sqlite3",restored_ledger/"ledger.sqlite3")
        must_refuse(lambda:PrivateLedger(restored_ledger),ValueError)
        private_write(restored_ledger/"ledger.key",os.urandom(32))
        must_refuse(lambda:PrivateLedger(restored_ledger),ValueError)
        private_write(restored_ledger/"ledger.key",(keys/"TEST-ledger.key").read_bytes())
        recovered=PrivateLedger(restored_ledger)
        assert counts(recovered.database)==expected_ledger
        assert recovered.enroll(PROPERTY,OWNER)==identity
        assert recovered.enroll("9900000002",OWNER)["duplicate_owner"]
        subprocess.run(["createdb","test_procovery_restored"],check=True)
        subprocess.run(["pg_restore","--exit-on-error","-d","test_procovery_restored",str(archive)],check=True)
        with psycopg.connect(dbname="test_procovery_restored") as conn:
            assert conn.execute("SELECT count(*) FROM private_documents").fetchone()[0]==doc_count
            vault=DocumentVault(conn,doc_key)
            assert [vault.get(r) for r in refs]==documents
            raw=[bytes(r[0]) for r in conn.execute("SELECT content FROM private_documents")]
            assert all(d not in item for item in raw for d in documents)
            wrong=keys/"TEST-wrong-document.key";private_write(wrong,Fernet.generate_key())
            must_refuse(lambda:DocumentVault(conn,wrong).get(refs[0]),InvalidToken)
        assert counts(restored/"operator.sqlite3")==expected_operator
        # Restored operator process uses independent disposable auth, no public listener.
        password=os.urandom(24).hex()
        server=make_server(PilotStore(restored/"operator.sqlite3"),password,port=0)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            url=f"http://127.0.0.1:{server.server_address[1]}/api/phase2/summary"
            try:urlopen(url,timeout=5)
            except HTTPError as e:assert e.code==401
            else:raise AssertionError("Unauthenticated restored workspace accepted")
            auth=base64.b64encode(("operator:"+password).encode()).decode()
            with urlopen(Request(url,headers={"Authorization":"Basic "+auth}),timeout=5) as r:
                assert json.load(r)==original_summary
        finally:server.shutdown();server.server_close();worker.join(timeout=5)
        print(json.dumps({"label":"TEST full-state restore","operator_tables":len(expected_operator),
            "operator_rows":sum(expected_operator.values()),"ledger_tables":len(expected_ledger),
            "ledger_rows":sum(expected_ledger.values()),"documents":doc_count,
            "phase2_groups":original_summary["total"],"wrong_missing_key_controls":"passed",
            "authenticated_restored_workspace":"passed","production_activation":False},sort_keys=True))
if __name__=="__main__":main()
