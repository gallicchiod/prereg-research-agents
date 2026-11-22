"""prereg_validation: validation toolkit for pre-registered quantitative research.

The package is deliberately small and strict: it fails loudly on missing inputs, never falls back silently, and
never reads market data by itself. Public modules: ``walkforward``, ``nulls``, ``power``, ``holm``, ``ledger``,
``costs``, ``causality``, ``seal``, ``verdict``.
"""
from __future__ import annotations

__version__ = "1.0.0"
PACKAGE_NAME = "prereg_validation"
DISTRIBUTION_NAME = "prereg-research-agents"

__all__ = ["__version__", "PACKAGE_NAME", "DISTRIBUTION_NAME"]
