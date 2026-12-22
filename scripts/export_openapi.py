"""Export the FastAPI-generated implementation schema for review."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import yaml

from app.main import app

root = ROOT
output = root / "docs" / "implementation-openapi.yaml"
output.parent.mkdir(exist_ok=True)
output.write_text(yaml.safe_dump(app.openapi(), sort_keys=False, allow_unicode=True), encoding="utf-8")
print(f"Exported {len(app.openapi()['paths'])} paths to {output.relative_to(root)}")
