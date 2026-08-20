"""trialops: protocol-as-code kernel for clinical trial operations.

Synthetic data only. This is not a validated EDC, eTMF, IRT, or
21 CFR Part 11 system.
"""

__version__ = "0.1.0"

from trialops.protocol import Protocol, load_protocol

__all__ = ["Protocol", "load_protocol", "__version__"]
