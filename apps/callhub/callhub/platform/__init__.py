"""Shared building blocks: config, database, HTTP, ids, clock and events.

`platform` must never import a feature module (calls, billing, tenants,
notifications, routing). Feature modules depend on platform, not the reverse.
"""
