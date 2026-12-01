"""Core claim-checking primitives shared by the repository's modules."""

from .claims import extract_claim_signals, verify_claim

__all__ = ["extract_claim_signals", "verify_claim"]
