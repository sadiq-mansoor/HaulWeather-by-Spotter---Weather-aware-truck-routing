import os

os.environ.setdefault("ALLOW_MISSING_SECRET_KEY", "1")
from .settings import *  # noqa: E402,F403
