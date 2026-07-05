from .base import *  # noqa: F403

DEBUG = True

# Статика админки отдаётся из app-директорий без collectstatic
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = True
