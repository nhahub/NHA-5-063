"""Verify immutable packaged files; extra local venv/database files are ignored."""
import hashlib
from pathlib import Path,PurePosixPath
root=Path(__file__).resolve().parent
seen=set();errors=[]
for line in (root/'BUNDLE_SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
    digest,name=line.split('  ',1);rel=PurePosixPath(name)
    if rel.is_absolute() or '..' in rel.parts or name in seen or len(digest)!=64:
        errors.append('Invalid entry: '+name);continue
    seen.add(name);p=root.joinpath(*rel.parts)
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:errors.append('Changed or missing: '+name)
if errors:raise SystemExit('\n'.join(errors))
print(f'PASS: {len(seen)} packaged file hashes match')
