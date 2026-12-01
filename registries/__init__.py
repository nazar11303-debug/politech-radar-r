"""Local registry-file adapters with explicit provenance and verification status."""

from .contracts import RegistryEntry, RegistryFieldMap, RegistryLookupResult
from .local import LocalRegistryAdapter

__all__ = [
    "LocalRegistryAdapter",
    "RegistryEntry",
    "RegistryFieldMap",
    "RegistryLookupResult",
]
