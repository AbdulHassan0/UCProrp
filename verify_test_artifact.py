"""Recheck exact downloaded TEST artifact; never access an archive or network."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from phase2_demo_build import FILES,scan_bundle,build
def verify(root):
    root=Path(root)
    if set(p.name for p in root.iterdir())!={"phase2"} or (root/"phase2").is_symlink():
        raise ValueError("Unexpected artifact root")
    site=root/"phase2"
    scan_bundle(site)
    # Compare all bytes to an independently rebuilt deterministic TEST projection.
    # No build output replaces downloaded data; browser tests consume downloaded files.
    with tempfile.TemporaryDirectory(prefix="TEST-recheck-") as tmp:
        expected=Path(tmp)/"phase2"
        build(expected)
        for name in sorted(FILES):
            actual=(site/name).read_bytes()
            if actual!=(expected/name).read_bytes():raise ValueError("Downloaded TEST asset differs from deterministic TEST build")
            print("TEST asset "+name+" sha256="+hashlib.sha256(actual).hexdigest()+" bytes="+str(len(actual)))
    print("Downloaded TEST artifact: all five assets byte-identical to fixed synthetic rebuild; original artifact retained")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact_directory")
    verify(p.parse_args().artifact_directory)
