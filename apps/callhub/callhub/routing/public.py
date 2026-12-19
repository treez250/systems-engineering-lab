"""The routing module's public interface."""

from __future__ import annotations

from .rules import RoutingTable, RuleSet, parse

__all__ = ["RoutingTable", "RuleSet", "parse"]
