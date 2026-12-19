"""Test restoring custom applications on a new machine."""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import pytest

from mackup import main, utils


class TestRestoreCustomApps(unittest.TestCase):
    """`mackup restore` must set up custom apps on a new machine.

    On a new machine the only local file is the mackup config; the custom
    application definitions only exist in the mackup folder backup, so they
    are unknown until the mackup app itself has been restored.
    """

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmpdir, True)

        self.home = os.path.join(self.tmpdir, "home")
        storage = os.path.join(self.tmpdir, "storage")
        self.mackup_folder = mackup_folder = os.path.join(storage, "Mackup")
        os.makedirs(self.home)
        os.makedirs(os.path.join(mackup_folder, ".mackup"))

        config = (
            "[storage]\n"
            "engine = file_system\n"
            f"path = {storage}\n"
            "directory = Mackup\n"
            "\n"
            "[applications_to_sync]\n"
            "mackup\n"
            "mycustom\n"
        )
        # The config file on the new machine, and its backup copy
        with open(os.path.join(self.home, ".mackup.cfg"), "w") as f:
            f.write(config)
        with open(os.path.join(mackup_folder, ".mackup.cfg"), "w") as f:
            f.write(config)

        # A custom application, only defined in the mackup folder backup
        with open(os.path.join(mackup_folder, ".mackup", "mycustom.cfg"), "w") as f:
            f.write(
                "[application]\n"
                "name = MyCustom\n"
                "\n"
                "[configuration_files]\n"
                ".mycustomrc\n",
            )
        with open(os.path.join(mackup_folder, ".mycustomrc"), "w") as f:
            f.write("custom app config\n")

        self.original_home = os.environ.get("HOME")
        os.environ["HOME"] = self.home
        self.addCleanup(self._restore_home)

        # These may be set on some user's systems
        self.original_xdg = os.environ.pop("XDG_CONFIG_HOME", None)
        self.addCleanup(self._restore_xdg)
        self.original_mackup_config = os.environ.pop("MACKUP_CONFIG", None)
        self.addCleanup(self._restore_mackup_config)

        self.original_force_yes = utils.FORCE_YES
        self.addCleanup(self._restore_force_yes)

    def _restore_home(self):
        if self.original_home is not None:
            os.environ["HOME"] = self.original_home
        else:
            os.environ.pop("HOME", None)

    def _restore_xdg(self):
        if self.original_xdg is not None:
            os.environ["XDG_CONFIG_HOME"] = self.original_xdg

    def _restore_mackup_config(self):
        if self.original_mackup_config is not None:
            os.environ["MACKUP_CONFIG"] = self.original_mackup_config

    def _restore_force_yes(self):
        utils.FORCE_YES = self.original_force_yes

    def test_restore_sets_up_custom_apps_on_a_new_machine(self):
        with patch.object(sys, "argv", ["mackup", "restore", "--force"]):
            main.main()

        # The mackup app and the custom app are both restored
        assert os.path.isfile(os.path.join(self.home, ".mackup", "mycustom.cfg"))
        with open(os.path.join(self.home, ".mycustomrc")) as f:
            assert f.read() == "custom app config\n"

    def test_dry_run_restore_lists_custom_apps_on_a_new_machine(self):
        # A dry run restores nothing, so the custom app definition is only in
        # the mackup folder: it must still be found, not reported unsupported
        buffer = io.StringIO()
        with (
            patch.object(sys, "argv", ["mackup", "restore", "--dry-run"]),
            contextlib.redirect_stdout(buffer),
        ):
            main.main()

        assert "Recovering .mycustomrc ..." in buffer.getvalue()
        assert not os.path.exists(os.path.join(self.home, ".mackup"))
        assert not os.path.exists(os.path.join(self.home, ".mycustomrc"))

    def test_dry_run_link_lists_custom_apps_on_a_new_machine(self):
        buffer = io.StringIO()
        with (
            patch.object(sys, "argv", ["mackup", "link", "--dry-run"]),
            contextlib.redirect_stdout(buffer),
        ):
            main.main()

        assert "Restoring .mycustomrc ..." in buffer.getvalue()
        assert not os.path.exists(os.path.join(self.home, ".mackup"))
        assert not os.path.exists(os.path.join(self.home, ".mycustomrc"))

    def test_dry_run_restore_keeps_existing_custom_apps(self):
        # On an existing machine, ~/.mackup holds a custom app the backup does
        # not have yet. A dry run can't know if the real run would replace
        # ~/.mackup, so it must keep reading the local custom apps
        local_apps_dir = os.path.join(self.home, ".mackup")
        shutil.copytree(os.path.join(self.mackup_folder, ".mackup"), local_apps_dir)
        with open(os.path.join(local_apps_dir, "localapp.cfg"), "w") as f:
            f.write("[application]\nname = LocalApp\n\n[configuration_files]\n")
            f.write(".localapprc\n")
        with open(os.path.join(self.home, ".mackup.cfg"), "a") as f:
            f.write("localapp\n")
        with open(os.path.join(self.mackup_folder, ".localapprc"), "w") as f:
            f.write("local app config\n")

        buffer = io.StringIO()
        with (
            patch.object(sys, "argv", ["mackup", "restore", "--dry-run"]),
            contextlib.redirect_stdout(buffer),
        ):
            main.main()

        assert "Recovering .localapprc ..." in buffer.getvalue()
        assert not os.path.exists(os.path.join(self.home, ".localapprc"))

    def test_misnamed_custom_app_in_backup_stops_before_any_change(self):
        # ~/.mackup is restored first: a file name that isn't supported in its
        # backup must be reported before ~/.mackup is replaced
        misnamed = os.path.join(self.mackup_folder, ".mackup", "MyApp.cfg")
        with open(misnamed, "w") as f:
            f.write("[application]\nname = MyApp\n")
        local_apps_dir = os.path.join(self.home, ".mackup")
        os.makedirs(local_apps_dir)
        with open(os.path.join(local_apps_dir, "localapp.cfg"), "w") as f:
            f.write("[application]\nname = LocalApp\n")

        for command in ("restore", "link"):
            with (
                self.subTest(command=command),
                patch.object(sys, "argv", ["mackup", command, "--force"]),
                pytest.raises(SystemExit) as excinfo,
            ):
                main.main()

            assert misnamed in str(excinfo.value)
            assert os.listdir(local_apps_dir) == ["localapp.cfg"]
            assert not os.path.islink(local_apps_dir)
            assert not os.path.exists(os.path.join(self.home, ".mycustomrc"))
