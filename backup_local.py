"""Verified local SQLite backup and restore; never uploads or overwrites a database."""
import argparse,os,sqlite3,tempfile
from pathlib import Path

def check(conn):
    if conn.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
        raise ValueError("Database integrity check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Foreign key integrity check failed")
    if conn.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='leads'").fetchone()[0]!=1:
        raise ValueError("Not a RecoveryDesk database")

def copy_database(source,destination):
    src=Path(source).expanduser().resolve(strict=True)
    dst=Path(destination).expanduser().absolute()
    if not src.is_file():raise ValueError("Source must be a database file")
    if dst.exists() or dst.is_symlink():raise FileExistsError("Destination exists; refusing overwrite")
    dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,temp=tempfile.mkstemp(prefix=".recoverydesk-",suffix=".sqlite3",dir=dst.parent)
    os.close(fd)
    try:
        a=sqlite3.connect(src.as_uri()+"?mode=ro",uri=True,timeout=10)
        try:
            check(a)
            b=sqlite3.connect(temp)
            try:
                a.backup(b,pages=256,sleep=.05)
                check(b)
            finally:b.close()
        finally:a.close()
        if os.name=="posix":os.chmod(temp,0o600)
        # Hard-link publication is atomic and refuses to overwrite even on a race.
        os.link(temp,dst)
        return dst
    finally:
        Path(temp).unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=["backup","restore"])
    p.add_argument("source")
    p.add_argument("destination")
    p.add_argument("--confirm-local",action="store_true",help="Confirm protected local storage, no cloud/public sync")
    a=p.parse_args()
    if not a.confirm_local:p.error("Confirm protected local storage")
    try:copy_database(a.source,a.destination)
    except (OSError,ValueError,sqlite3.Error) as e:p.exit(1,"Backup/restore failed: "+type(e).__name__+"\n")
    print("Verified database copy created. Original unchanged.")
if __name__=="__main__":main()
