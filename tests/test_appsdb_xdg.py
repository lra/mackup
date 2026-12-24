"""Tests for ApplicationsDatabase XDG support."""

import os
import unittest

import pytest

from mackup.appsdb import ApplicationsDatabase


class TestApplicationsDatabaseXDG(unittest.TestCase):
    """Test XDG Base Directory support for custom applications."""

    def setUp(self):
        """Set up test fixtures."""
        realpath = os.path.dirname(os.path.realpath(__file__))
        self.fixtures_path = os.path.join(realpath, "fixtures")
        self._original_home = os.environ.get("HOME")
        self._original_xdg_config_home = os.environ.get("XDG_CONFIG_HOME")
        os.environ["HOME"] = self.fixtures_path

        # Clear XDG_CONFIG_HOME to ensure clean state
        os.environ.pop("XDG_CONFIG_HOME", None)

    def tearDown(self):
        """Restore environment variables modified during tests."""
        if self._original_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._original_home

        if self._original_xdg_config_home is None:
            os.environ.pop("XDG_CONFIG_HOME", None)
        else:
            os.environ["XDG_CONFIG_HOME"] = self._original_xdg_config_home
    def test_legacy_custom_apps_dir(self):
        """Test that legacy ~/.mackup/ directory is found."""
        # Don't set XDG_CONFIG_HOME, only legacy should be found
        config_files = ApplicationsDatabase.get_config_files()
        filenames = {os.path.basename(f) for f in config_files}

        assert "legacy-test-app.cfg" in filenames

    def test_xdg_custom_apps_dir(self):
        """Test that XDG custom apps directory is found."""
        xdg_config = os.path.join(self.fixtures_path, "xdg-config-home")
        os.environ["XDG_CONFIG_HOME"] = xdg_config

        config_files = ApplicationsDatabase.get_config_files()
        filenames = {os.path.basename(f) for f in config_files}

        assert "xdg-test-app.cfg" in filenames

    def test_legacy_takes_priority_over_xdg(self):
        """Test that legacy directory takes priority when same app exists."""
        xdg_config = os.path.join(self.fixtures_path, "xdg-config-home")
        os.environ["XDG_CONFIG_HOME"] = xdg_config

        config_files = ApplicationsDatabase.get_config_files()

        # Find the priority-test-app.cfg file
        priority_files = [f for f in config_files if "priority-test-app.cfg" in f]

        # Should only have one file (legacy should win)
        assert len(priority_files) == 1

        # Should be from legacy directory
        assert ".mackup" in priority_files[0]
        assert "xdg-config-home" not in priority_files[0]

    def test_both_directories_merged(self):
        """Test that apps from both directories are available."""
        xdg_config = os.path.join(self.fixtures_path, "xdg-config-home")
        os.environ["XDG_CONFIG_HOME"] = xdg_config

        config_files = ApplicationsDatabase.get_config_files()
        filenames = {os.path.basename(f) for f in config_files}

        # Both unique apps should be present
        assert "legacy-test-app.cfg" in filenames
        assert "xdg-test-app.cfg" in filenames

    def test_xdg_default_fallback(self):
        """Test that XDG falls back to ~/.config when XDG_CONFIG_HOME is not set."""
        # Unset XDG_CONFIG_HOME - should fall back to ~/.config
        os.environ.pop("XDG_CONFIG_HOME", None)

        # This test just verifies the code doesn't crash
        # In real scenario, ~/.config/mackup/applications/ would be checked
        config_files = ApplicationsDatabase.get_config_files()

        # Should at least contain stock apps and legacy custom apps
        assert len(config_files) > 0

    def test_applications_database_loads_xdg_apps(self):
        """Test that ApplicationsDatabase correctly loads apps from XDG."""
        xdg_config = os.path.join(self.fixtures_path, "xdg-config-home")
        os.environ["XDG_CONFIG_HOME"] = xdg_config

        db = ApplicationsDatabase()

        # XDG app should be loaded
        assert "xdg-test-app" in db.get_app_names()
        assert db.get_name("xdg-test-app") == "XDG Test App"

    def test_applications_database_priority_loads_legacy(self):
        """Test ApplicationsDatabase loads legacy version when app exists."""
        xdg_config = os.path.join(self.fixtures_path, "xdg-config-home")
        os.environ["XDG_CONFIG_HOME"] = xdg_config

        db = ApplicationsDatabase()

        # Priority app should load the legacy version
        assert "priority-test-app" in db.get_app_names()
        assert db.get_name("priority-test-app") == "Priority Test App Legacy"


@pytest.mark.parametrize("xdg_config_home", [None, ""], ids=["unset", "empty"])
def test_custom_app_discovery_uses_default_xdg_home(
    tmp_path, monkeypatch, xdg_config_home,
):
    monkeypatch.setenv("HOME", str(tmp_path))
    if xdg_config_home is None:
        monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    else:
        monkeypatch.setenv("XDG_CONFIG_HOME", xdg_config_home)

    app_config = tmp_path / ".config/mackup/applications/example.cfg"
    app_config.parent.mkdir(parents=True)
    app_config.write_text("[application]\nname = Example\n")

    assert str(app_config) in ApplicationsDatabase.get_config_files()


@pytest.mark.parametrize("xdg_config_home", ["", "custom-config"])
def test_xdg_application_paths_use_config_home(tmp_path, monkeypatch, xdg_config_home):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv(
        "XDG_CONFIG_HOME", str(tmp_path / xdg_config_home) if xdg_config_home else "",
    )
    app_config = tmp_path / ".mackup/example.cfg"
    app_config.parent.mkdir()
    app_config.write_text(
        "[application]\nname = Example\n[xdg_configuration_files]\nexample/settings\n",
    )

    assert ApplicationsDatabase().get_files("example") == {
        f"{xdg_config_home or '.config'}/example/settings",
    }


def test_relative_xdg_config_home_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", "relative-config")

    with pytest.raises(
        ValueError, match="must be somewhere within your home directory",
    ):
        ApplicationsDatabase()


if __name__ == "__main__":
    unittest.main()
