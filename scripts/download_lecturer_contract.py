"""Download and verify the team's canonical lecturer OpenAPI contract."""
import hashlib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://raw.githubusercontent.com/Nodidlonra/library-management-system/0c4a7a7bfb407ab9147c19a8fc7cb11bf1a4f3c0/library-openapi-spec.yaml"
EXPECTED_BLOB_SHA = "174957034965176a652048e1b715439410b0c168"

with urllib.request.urlopen(URL, timeout=30) as response:
    content = response.read()
blob = b"blob " + str(len(content)).encode("ascii") + b"\0" + content
actual = hashlib.sha1(blob).hexdigest()
if actual != EXPECTED_BLOB_SHA:
    raise SystemExit(f"Contract SHA mismatch. Expected {EXPECTED_BLOB_SHA}, received {actual}.")
path = ROOT / "library-openapi-spec.yaml"
path.write_bytes(content)
print(f"Verified lecturer contract and saved {path.name} ({len(content)} bytes).")
