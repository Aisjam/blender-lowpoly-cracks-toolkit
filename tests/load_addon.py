"""Load the extension checkout from any repository directory name."""
import importlib.util
import sys
from pathlib import Path

PACKAGE = "lp_cracks_toolkit"
root = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    PACKAGE, root / "__init__.py", submodule_search_locations=[str(root)]
)
module = importlib.util.module_from_spec(spec)
sys.modules[PACKAGE] = module
spec.loader.exec_module(module)
