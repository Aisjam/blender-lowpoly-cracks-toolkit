"""Build an installable Blender extension ZIP from the repository source."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import tomllib

root = Path(__file__).resolve().parent
source = root
with (source / "blender_manifest.toml").open("rb") as f:
    version = tomllib.load(f)["version"]
output = root / "releases" / f"LP_Cracks_Toolkit_{version}.zip"
output.parent.mkdir(exist_ok=True)
with ZipFile(output, "w", ZIP_DEFLATED) as archive:
    for name in ("__init__.py", "surface.py", "blender_manifest.toml", "README.md", "LICENSE"):
        archive.write(root / name, name)
print(output)
