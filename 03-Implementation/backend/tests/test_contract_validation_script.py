import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _digest():
    return {p.name + str(p.parent.name): hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT / "examples").rglob("*.json")}


def test_validate_script_passes():
    r = subprocess.run([sys.executable, "scripts/validate_examples.py"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-800:]
    assert "FAIL" not in r.stdout


def test_check_mode_never_rewrites_files():
    before = _digest()
    r = subprocess.run([sys.executable, "scripts/generate_examples.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and _digest() == before


def test_check_mode_detects_drift(tmp_path, monkeypatch):
    target = ROOT / "examples" / "sample_text_claims.json"
    original = target.read_bytes()
    try:
        target.write_bytes(original.replace(b"dress", b"gown", 1))
        r = subprocess.run([sys.executable, "scripts/generate_examples.py", "--check"], cwd=ROOT, capture_output=True, text=True)
        assert r.returncode == 1 and "DRIFT" in r.stdout
        assert target.read_bytes() != original  # check mode did not silently repair it
    finally:
        target.write_bytes(original)
