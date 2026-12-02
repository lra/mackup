import os
import unittest
from unittest.mock import patch

from mackup.appsdb import ApplicationsDatabase


class TestMatchAppName(unittest.TestCase):
    def setUp(self):
        realpath = os.path.dirname(os.path.realpath(__file__))
        patcher = patch.dict(os.environ, {"HOME": os.path.join(realpath, "fixtures")})
        patcher.start()
        self.addCleanup(patcher.stop)

        # these may be set on some user's systems
        os.environ.pop("XDG_CONFIG_HOME", None)
        os.environ.pop("MACKUP_CONFIG", None)

        self.app_db = ApplicationsDatabase()
        for app_name in ("Vim", "MyApp", "Twin", "TWIN"):
            self.app_db.apps[app_name] = {"name": app_name}

    def test_exact_match_wins(self):
        assert self.app_db.match_app_name("vim") == "vim"

    def test_matches_ignoring_case(self):
        assert self.app_db.match_app_name("myapp") == "MyApp"

    def test_unknown_or_ambiguous_name_is_returned_as_is(self):
        assert self.app_db.match_app_name("no-such-app") == "no-such-app"
        assert self.app_db.match_app_name("twin") == "twin"
