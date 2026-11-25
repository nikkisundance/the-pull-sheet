"""
Local-only settings module for the built-in browser preview.
Connects to the same local Postgres database as the default settings
(no separate copy to keep in sync). Not used in normal development or
production; not imported by anything else.
"""
from .settings import *  # noqa: F401,F403
