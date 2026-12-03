"""Load the pure engine modules without importing Home Assistant."""
import importlib.util
import sys
import types
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "calitateaer"

if "calitateaer" not in sys.modules:
    package = types.ModuleType("calitateaer")
    package.__path__ = [str(PACKAGE_DIR)]
    sys.modules["calitateaer"] = package
    for name in ("const", "national"):
        spec = importlib.util.spec_from_file_location(f"calitateaer.{name}", PACKAGE_DIR / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
