"""
Local-only override for previewing templates before Postgres is available.
Not used in normal development or production; not imported by anything else.
"""
from .settings import *  # noqa: F401,F403

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'preview.sqlite3',
    }
}
