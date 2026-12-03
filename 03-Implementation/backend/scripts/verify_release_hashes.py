"""Verify shipped manifest before modifying the extracted release."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a=p.parse_args()
    root=a.root.resolve();seen=set();errors=[]
    for line in (root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest,name=line.split('  ',1);rel=PurePosixPath(name)
        if rel.is_absolute() or '..' in rel.parts or name in seen or len(digest)!=64:
            errors.append('Invalid manifest entry: '+name);continue
        seen.add(name);path=root.joinpath(*rel.parts)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:errors.append('Missing or changed: '+name)
    if errors:
        print('\n'.join(errors));return 1
    print(f'PASS: {len(seen)} packaged file hashes match. Extra local files are not checked.');return 0
if __name__=='__main__':raise SystemExit(main())
