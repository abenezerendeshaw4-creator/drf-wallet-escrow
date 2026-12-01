import os

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-that-is-at-least-32-bytes")

from config.settings import *  # noqa: E402,F403

# Fast hashing keeps the suite quick; never use outside tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SECURE_SSL_REDIRECT = False
