"""
Secret key of the Django installation.

Django signs the session data, the login state of the users and the notices
that are kept in cookies with this key. The key therefore has to differ from
installation to installation and must not be stored in the repository.

The key is taken from the first of these places that provides one:

1. the environment variable ``SASP_SECRET_KEY``,
2. ``secret_key`` in the section ``[Django]`` of ``config/keys.ini``,
3. the file ``config/secret_key.txt``. If the file does not exist, it is
   created with a random key on the first start.

None of these places is under version control.
"""

import configparser
import os
import secrets
import time
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

ENV_VARIABLE = "SASP_SECRET_KEY"
KEYS_FILE_NAME = "keys.ini"
KEYS_SECTION = "Django"
KEYS_OPTION = "secret_key"
KEY_FILE_NAME = "secret_key.txt"

# Django's deployment check asks for at least 50 characters.
MIN_LENGTH = 50
# Prefix of the keys that "django-admin startproject" writes into new settings
# files. Such a key was part of this repository in the past and is public.
INSECURE_PREFIX = "django-insecure-"


def _validated(key: str, source: str) -> str:
    """Return the key, or raise an error that names the place it came from."""
    if len(key) < MIN_LENGTH:
        raise ImproperlyConfigured(
            f"The secret key from {source} has {len(key)} characters. "
            f"At least {MIN_LENGTH} are required."
        )
    if key.startswith(INSECURE_PREFIX):
        raise ImproperlyConfigured(
            f"The secret key from {source} starts with '{INSECURE_PREFIX}'. "
            "Keys of this kind are development keys. Replace it with a new random key."
        )
    return key


def _from_keys_file(keys_file: Path) -> str:
    """Read the key from keys.ini. Returns '' if the file or the entry is missing."""
    # No interpolation: a key may contain the character '%'.
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(keys_file)
    return parser.get(KEYS_SECTION, KEYS_OPTION, fallback="").strip()


def _read_key_file(key_file: Path) -> str:
    """Read the key file. Waits a moment if another process is still writing it."""
    for _ in range(100):
        try:
            key = key_file.read_text(encoding="utf-8").strip()
        except OSError as error:
            raise ImproperlyConfigured(
                f"The key file {key_file} could not be read ({error}). The user "
                "that runs SASP needs read access to it."
            ) from error
        if key:
            return key
        time.sleep(0.02)
    raise ImproperlyConfigured(
        f"The key file {key_file} is empty. Delete it to have a new key created."
    )


def _from_key_file(key_file: Path) -> str:
    """Read the key file. Creates it with a random key if it does not exist."""
    try:
        # O_EXCL: only one process creates the file if several start at once.
        descriptor = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return _read_key_file(key_file)
    except OSError as error:
        raise ImproperlyConfigured(
            f"No secret key is configured and the key file {key_file} could not "
            f"be created ({error}). Set the environment variable {ENV_VARIABLE} "
            f"or '{KEYS_OPTION}' in the section [{KEYS_SECTION}] of {KEYS_FILE_NAME}."
        ) from error
    key = secrets.token_urlsafe(50)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(key)
    return key


def load_secret_key(config_dir: Path) -> str:
    """Return the secret key of this installation.

    ``config_dir`` is the folder that holds ``keys.ini``.
    """
    config_dir = Path(config_dir)

    key = os.environ.get(ENV_VARIABLE, "").strip()
    if key:
        return _validated(key, f"the environment variable {ENV_VARIABLE}")

    keys_file = config_dir / KEYS_FILE_NAME
    key = _from_keys_file(keys_file)
    if key:
        return _validated(key, str(keys_file))

    key_file = config_dir / KEY_FILE_NAME
    return _validated(_from_key_file(key_file), str(key_file))
