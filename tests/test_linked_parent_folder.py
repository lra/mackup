"""Test the files whose parent folder is a link to the Mackup folder."""

import os
from unittest.mock import Mock

import pytest

from mackup import utils
from mackup.application import ApplicationProfile
from mackup.mackup import Mackup


@pytest.mark.parametrize(
    "action",
    [
        "copy_files_to_mackup_folder",
        "copy_files_from_mackup_folder",
        "link_install",
        "link",
        "link_uninstall",
    ],
)
def test_keeps_the_only_copy(action, tmp_path, monkeypatch):
    """~/.config links to Mackup/.config, so both paths are the same file."""
    home = tmp_path / "home"
    mackup_folder = tmp_path / "Mackup"
    (mackup_folder / ".config" / "app").mkdir(parents=True)
    (mackup_folder / ".config" / "app" / "conf").write_text("folder")
    (mackup_folder / ".config" / "hub").write_text("file")
    home.mkdir()
    (home / ".config").symlink_to(mackup_folder / ".config")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(utils, "FORCE_YES", True)

    mackup = Mock(spec=Mackup)
    mackup.mackup_folder = str(mackup_folder)
    app = ApplicationProfile(
        mackup, {".config/app", ".config/hub"}, dry_run=False, verbose=False,
    )
    getattr(app, action)()

    for config in (home / ".config", mackup_folder / ".config"):
        assert os.path.realpath(config) == str(mackup_folder / ".config")
        assert not (config / "app").is_symlink()
        assert (config / "app" / "conf").read_text() == "folder"
        assert not (config / "hub").is_symlink()
        assert (config / "hub").read_text() == "file"
