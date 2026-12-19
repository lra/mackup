import os
import tempfile
import unittest
from unittest.mock import patch

import pytest

from mackup.appsdb import ApplicationsDatabase


class TestAppNames(unittest.TestCase):
    def setUp(self):
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        self.home = tmpdir.name

        patcher = patch.dict(os.environ, {"HOME": self.home})
        patcher.start()
        self.addCleanup(patcher.stop)

        # this may be set on some user's systems
        os.environ.pop("XDG_CONFIG_HOME", None)

    def add_app(self, filename, name="My App"):
        path = os.path.join(self.home, filename)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"[application]\nname = {name}\n")
            f.write("[configuration_files]\n.my-app\n")
        return path

    def test_display_name_is_plain_text(self):
        for name in (
            "100% Local",
            "100%% Local",
            "Trailing %",
            "50%(off) App",
            "App %(beta)s",
            "App %(name)s",
            "#1 App; [a=b]: c",
        ):
            with self.subTest(name=name):
                self.add_app("my-app.cfg", name)

                app_db = ApplicationsDatabase(custom_apps_dir=self.home)

                assert app_db.get_name("my-app") == name
                assert app_db.get_files("my-app") == {".my-app"}

    def test_valid_file_names(self):
        for app_name in ("vim", "my-app", "1password-4", "7"):
            with self.subTest(app_name=app_name):
                self.add_app(f"{app_name}.cfg")

                app_db = ApplicationsDatabase(custom_apps_dir=self.home)

                assert app_db.get_name(app_name) == "My App"

    def test_invalid_file_names(self):
        for app_name in (
            "MyApp",
            "my_app",
            "my.app",
            "my app",
            "100%",
            "caf\u00e9",
            "a=b",
            "#app",
            "[app]",
            "-app",
            "app\n",
            "",
        ):
            with self.subTest(app_name=app_name):
                path = self.add_app(f"{app_name}.cfg")

                with pytest.raises(SystemExit) as excinfo:
                    ApplicationsDatabase(custom_apps_dir=self.home)

                assert f"  {path}\n" in str(excinfo.value)
                os.remove(path)

    def test_all_invalid_file_names_are_reported(self):
        paths = [self.add_app("MyApp.cfg"), self.add_app("other_app.cfg")]
        self.add_app("my-app.cfg")

        with pytest.raises(SystemExit) as excinfo:
            ApplicationsDatabase(custom_apps_dir=self.home)

        for path in paths:
            assert path in str(excinfo.value)
        assert "  " + os.path.join(self.home, "my-app.cfg") not in str(excinfo.value)
