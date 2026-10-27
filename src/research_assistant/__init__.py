"""Source-backed research discovery. Imports fingerprint code without provisioning or dispatch."""

from research_assistant.code_identity import lock_hash, package_hash

IMPORTED_CODE_HASH = package_hash()
IMPORTED_LOCK_HASH = lock_hash()

__version__ = "0.1.0"
