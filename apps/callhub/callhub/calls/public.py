"""The calls module's public interface."""

from __future__ import annotations

from .api import register_routes
from .dialer import DialerWorker
from .provider import HttpProvider, SimulatedProvider, make_provider
from .service import STATUSES, TERMINAL, TRANSITIONS
from . import store as _store


def configure(settings) -> None:
    """Apply settings that change how the calls module stores data (module 08)."""
    _store.DEST_WRITE_MODE = settings.dest_write_mode
    _store.DEST_READ_MODE = settings.dest_read_mode

__all__ = [
    "configure", "register_routes", "DialerWorker", "HttpProvider", "SimulatedProvider", "make_provider",
    "STATUSES", "TERMINAL", "TRANSITIONS",
]
