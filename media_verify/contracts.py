"""Contract for local media inspection with explicit verification limits."""

from pathlib import Path
from typing import Any, Mapping, Protocol


class MediaVerifier(Protocol):
    """A verifier that separates measurable file properties from authenticity."""

    def verify(self, media: str | Path) -> Mapping[str, Any]:
        """Return file measurements, metadata status, signals, and limitations."""
        ...
