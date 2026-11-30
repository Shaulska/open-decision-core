"""Independent decision-evidence auditor (experimental MVP)."""
from .core import audit, replay, verify, verify_export, split_check, digest
from .io import load, loads
__version__ = '0.5.0.dev0'
