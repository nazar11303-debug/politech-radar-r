"""Local media-file inspection; authenticity always remains unverified."""

from .local import LocalMediaVerifier, inspect_media

__all__ = ["LocalMediaVerifier", "inspect_media"]
