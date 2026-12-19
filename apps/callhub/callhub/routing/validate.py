"""Check a routing config before it goes live.

MODULE 07 (Cloudflare: incidents) - you write `problems()`. Tests: ./lab check 07

A config file is code: one bad rule can take down every call. Check at least:
  * the shape: an integer version; rules with name, pattern and queue
  * rule names are unique; queue names look like queue names
  * every pattern compiles
  * every pattern is FAST, even on nasty inputs. Python's re module backtracks:
    a pattern such as ([a-z0-9]+\\.?)+ can take seconds on a 25-character string,
    and while it runs, the whole server waits.

STARTER VERSION: accepts everything.
"""

from __future__ import annotations


def problems(raw: dict) -> list[str]:
    """Return a list of human-readable problems. An empty list means the config may go live."""
    return []
