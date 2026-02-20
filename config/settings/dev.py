from .base import *  # noqa

DEBUG = True

# Use local in-memory cache instead of Memcached
CACHES["default"] = {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    "LOCATION": "dev-local",
}

# (Optional) If anything triggers Celery tasks during requests, run them inline
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
