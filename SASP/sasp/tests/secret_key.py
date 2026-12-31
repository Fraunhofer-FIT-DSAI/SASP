import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from django.core.exceptions import ImproperlyConfigured

from sasp_web.secret_key import (
    ENV_VARIABLE, KEY_FILE_NAME, KEYS_FILE_NAME, MIN_LENGTH, load_secret_key
)

# Folder that holds manage.py and the package sasp_web
PROJECT_DIR = Path(__file__).resolve().parent.parent.parent


class TestSecretKey(unittest.TestCase):
    """The secret key comes from the environment, keys.ini or a local key file."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config_dir = Path(folder.name)
        # The tests must not depend on the environment of the machine.
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop(ENV_VARIABLE, None)

    def write_keys_file(self, key: str):
        (self.config_dir / KEYS_FILE_NAME).write_text(
            f"[Wiki]\nbot_password=***\n[Django]\nsecret_key={key}\n", encoding="utf-8"
        )

    def test_key_file_is_created_and_reused(self):
        key = load_secret_key(self.config_dir)
        key_file = self.config_dir / KEY_FILE_NAME
        self.assertGreaterEqual(len(key), MIN_LENGTH)
        self.assertEqual(key_file.read_text(encoding="utf-8"), key)
        self.assertEqual(load_secret_key(self.config_dir), key)

    @unittest.skipIf(os.name == "nt", "File modes are not available on Windows")
    def test_key_file_is_private(self):
        load_secret_key(self.config_dir)
        mode = stat.S_IMODE((self.config_dir / KEY_FILE_NAME).stat().st_mode)
        self.assertEqual(mode, 0o600)

    def test_installations_get_different_keys(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertNotEqual(load_secret_key(self.config_dir), load_secret_key(Path(other)))

    def test_keys_file_is_used(self):
        key = "k" * MIN_LENGTH
        self.write_keys_file(key)
        self.assertEqual(load_secret_key(self.config_dir), key)
        self.assertFalse((self.config_dir / KEY_FILE_NAME).exists())

    def test_empty_entry_in_keys_file_falls_back_to_key_file(self):
        self.write_keys_file("")
        key = load_secret_key(self.config_dir)
        self.assertGreaterEqual(len(key), MIN_LENGTH)
        self.assertTrue((self.config_dir / KEY_FILE_NAME).exists())

    def test_percent_sign_in_keys_file(self):
        key = "%" + "k" * MIN_LENGTH
        self.write_keys_file(key)
        self.assertEqual(load_secret_key(self.config_dir), key)

    def test_environment_takes_precedence(self):
        self.write_keys_file("k" * MIN_LENGTH)
        os.environ[ENV_VARIABLE] = "e" * MIN_LENGTH
        self.assertEqual(load_secret_key(self.config_dir), "e" * MIN_LENGTH)

    def test_short_key_is_rejected(self):
        os.environ[ENV_VARIABLE] = "e" * (MIN_LENGTH - 1)
        with self.assertRaises(ImproperlyConfigured):
            load_secret_key(self.config_dir)

    def test_development_key_is_rejected(self):
        self.write_keys_file("django-insecure-" + "k" * MIN_LENGTH)
        with self.assertRaises(ImproperlyConfigured):
            load_secret_key(self.config_dir)

    def test_empty_key_file_is_rejected(self):
        (self.config_dir / KEY_FILE_NAME).write_text("", encoding="utf-8")
        with mock.patch("sasp_web.secret_key.time.sleep"):
            with self.assertRaises(ImproperlyConfigured):
                load_secret_key(self.config_dir)

    @unittest.skipIf(
        os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
        "Needs file modes and a user without administrator rights",
    )
    def test_unreadable_key_file_gives_a_clear_error(self):
        load_secret_key(self.config_dir)
        key_file = self.config_dir / KEY_FILE_NAME
        key_file.chmod(0o000)
        self.addCleanup(key_file.chmod, 0o600)
        with self.assertRaises(ImproperlyConfigured):
            load_secret_key(self.config_dir)

    def test_missing_folder_gives_a_clear_error(self):
        with self.assertRaises(ImproperlyConfigured):
            load_secret_key(self.config_dir / "missing")

    def test_processes_that_start_together_share_one_key(self):
        code = (
            "import sys; from sasp_web.secret_key import load_secret_key; "
            "print(load_secret_key(sys.argv[1]))"
        )
        processes = [
            subprocess.Popen(
                [sys.executable, "-c", code, str(self.config_dir)],
                cwd=PROJECT_DIR, stdout=subprocess.PIPE, text=True,
            )
            for _ in range(8)
        ]
        keys = {process.communicate()[0].strip() for process in processes}
        self.assertEqual([process.returncode for process in processes], [0] * 8)
        self.assertEqual(len(keys), 1)
        self.assertGreaterEqual(len(keys.pop()), MIN_LENGTH)
