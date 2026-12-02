import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

import pytest

from mackup.appsdb import ApplicationsDatabase
from mackup.mackup import Mackup


class TestMackup(unittest.TestCase):
    def setUp(self):
        realpath = os.path.dirname(os.path.realpath(__file__))
        os.environ["HOME"] = os.path.join(realpath, "fixtures")

        # these may be set on some user's systems
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("MACKUP_CONFIG", None)

    def test_get_apps_to_backup_known_apps(self):
        # A config listing only supported apps returns exactly those apps
        mckp = Mackup("mackup-engine-file_system.cfg")
        apps = mckp.get_apps_to_backup(ApplicationsDatabase())
        assert apps == {"sabnzbd", "sublime-text-3", "x11"}

    def test_get_apps_to_backup_unknown_app_errors_cleanly(self):
        # A typo'd app name in applications_to_sync must fail with a clear
        # error naming the app, not crash later with a raw KeyError
        mckp = Mackup("mackup-apps_to_sync_unknown.cfg")
        with pytest.raises(SystemExit) as excinfo:
            mckp.get_apps_to_backup(ApplicationsDatabase())
        assert "this-app-does-not-exist" in str(excinfo.value)


class TestMackupCustomAppNames(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        patcher = patch.dict(os.environ, {"HOME": self.home})
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("MACKUP_CONFIG", None)

        custom_apps_dir = os.path.join(self.home, ".mackup")
        os.makedirs(custom_apps_dir)
        for app_name in ("MyApp", "OtherApp"):
            with open(os.path.join(custom_apps_dir, f"{app_name}.cfg"), "w") as f:
                f.write(f"[application]\nname = {app_name}\n")

    def test_get_apps_to_backup_matches_custom_apps_ignoring_case(self):
        # The config file lowercases the names it reads: MyApp must still be
        # found, and OtherApp still ignored
        with open(os.path.join(self.home, ".mackup.cfg"), "w") as f:
            f.write(
                "[storage]\n"
                "engine = file_system\n"
                "path = some/folder\n"
                "\n"
                "[applications_to_sync]\n"
                "MyApp\n"
                "OtherApp\n"
                "vim\n"
                "\n"
                "[applications_to_ignore]\n"
                "OtherApp\n",
            )

        mckp = Mackup()
        assert mckp.get_apps_to_backup(ApplicationsDatabase()) == {"MyApp", "vim"}
