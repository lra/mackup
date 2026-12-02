import os
import unittest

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
