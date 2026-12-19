"""CallHub: a small call-session and webhook platform used by the workshop.

The package is a modular monolith. Each feature module lives in its own folder
and exposes a `public.py`. Other modules may import only that file, plus
`callhub.platform`. Module 02 teaches you to enforce this rule.
"""

__version__ = "0.1.0"
