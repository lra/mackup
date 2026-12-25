import functools
import os
import platform
import socket
import sqlite3
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import pytest

from mackup import utils


def convert_to_octal(file_name):
    """
    Using os.stat, returns file permissions (read, write, execute) as an octal.
    """
    return oct(os.stat(file_name)[stat.ST_MODE])[-3:]


def delete_or_time_out(path):
    """
    Delete path, but fail instead of hanging if a command waits on a named pipe.
    """
    call = functools.partial(subprocess.call, timeout=10)
    with patch.object(utils.subprocess, "call", call):
        utils.delete(path)


class TestMackup(unittest.TestCase):
    def test_confirm_yes(self):
        # Override the input used in utils
        with patch.object(utils, "input", return_value="Yes", create=True):
            assert utils.confirm("Answer Yes to this question")

    def test_confirm_no(self):
        # Override the input used in utils
        with patch.object(utils, "input", return_value="No", create=True):
            assert not utils.confirm("Answer No to this question")

    def test_confirm_typo(self):
        # Override the input used in utils
        with patch.object(utils, "input", return_value="No", create=True):
            assert not utils.confirm("Answer garbage to this question")

    def test_delete_file(self):
        # Create a tmp file
        with tempfile.NamedTemporaryFile(delete=False) as tfile:
            tfpath = tfile.name

        # Make sure the created file exists
        assert os.path.isfile(tfpath)

        # Check if mackup can really delete it
        utils.delete(tfpath)
        assert not os.path.exists(tfpath)

    def test_delete_folder_recursively(self):
        # Create a tmp folder
        tfpath = tempfile.mkdtemp()

        # Let's put a file in it just for fun
        with tempfile.NamedTemporaryFile(dir=tfpath, delete=False) as tfile:
            filepath = tfile.name

        # Let's put another folder in it
        subfolder_path = tempfile.mkdtemp(dir=tfpath)

        # And a file in the subfolder
        with tempfile.NamedTemporaryFile(dir=subfolder_path, delete=False) as tfile:
            subfilepath = tfile.name

        # Make sure the created files and folders exists
        assert os.path.isdir(tfpath)
        assert os.path.isfile(filepath)
        assert os.path.isdir(subfolder_path)
        assert os.path.isfile(subfilepath)

        # Check if mackup can really delete it
        utils.delete(tfpath)
        assert not os.path.exists(tfpath)
        assert not os.path.exists(filepath)
        assert not os.path.exists(subfolder_path)
        assert not os.path.exists(subfilepath)

    def test_delete_folder_with_named_pipe(self):
        tfpath = tempfile.mkdtemp()
        os.mkfifo(os.path.join(tfpath, "pipe"))

        delete_or_time_out(tfpath)
        assert not os.path.exists(tfpath)

    def test_copy_file(self):
        # Create a tmp file
        with tempfile.NamedTemporaryFile(delete=False) as tfile:
            srcfile = tfile.name

        # Create a tmp folder
        dstpath = tempfile.mkdtemp()
        # Set the destination filename
        dstfile = os.path.join(dstpath, "subfolder", os.path.basename(srcfile))

        # Make sure the source file and destination folder exist and the
        # destination file doesn't yet exist
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert not os.path.exists(dstfile)

        # Check if mackup can copy it
        utils.copy(srcfile, dstfile)
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert os.path.exists(dstfile)

        # Let's clean up
        utils.delete(srcfile)
        utils.delete(dstpath)

    def test_copy_fail(self):
        # Create a tmp FIFO file
        with tempfile.NamedTemporaryFile() as tfile:
            srcfile = tfile.name
        os.mkfifo(srcfile)

        # Create a tmp folder
        dstpath = tempfile.mkdtemp()
        # Set the destination filename
        dstfile = os.path.join(dstpath, "subfolder", os.path.basename(srcfile))

        # Make sure the source file and destination folder exist and the
        # destination file doesn't yet exist
        assert not os.path.isfile(srcfile)
        assert stat.S_ISFIFO(os.stat(srcfile).st_mode)
        assert os.path.isdir(dstpath)
        assert not os.path.exists(dstfile)

        # Check if mackup can copy it
        with pytest.raises(ValueError, match="Unsupported file"):
            utils.copy(srcfile, dstfile)
        assert not os.path.isfile(srcfile)
        assert stat.S_ISFIFO(os.stat(srcfile).st_mode)
        assert os.path.isdir(dstpath)
        assert not os.path.exists(dstfile)

        # Let's clean up
        delete_or_time_out(srcfile)
        utils.delete(dstpath)

    def test_copy_file_to_dir(self):
        """Copies a file to a destination folder that already exists."""
        # Create a tmp folder
        srcpath = tempfile.mkdtemp()

        # Create a tmp file
        with tempfile.NamedTemporaryFile(delete=False, dir=srcpath) as tfile:
            srcfile = tfile.name

        # Create a tmp folder
        dstpath = tempfile.mkdtemp()

        # Set the destination filename
        srcpath_basename = os.path.basename(srcpath)
        dstfile = os.path.join(
            dstpath, "subfolder", srcpath_basename, os.path.basename(srcfile),
        )
        # Make sure the source file and destination folder exist and the
        # destination file doesn't yet exist
        assert os.path.isdir(srcpath)
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert not os.path.exists(dstfile)

        # Check if mackup can copy it
        utils.copy(srcfile, dstfile)
        assert os.path.isdir(srcpath)
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert os.path.exists(dstfile)

        # Let's clean up
        utils.delete(srcpath)
        utils.delete(dstpath)

    def test_copy_dir(self):
        """Copies a directory recursively to the destination path."""
        # Create a tmp folder
        srcpath = tempfile.mkdtemp()

        # Create a tmp file
        with tempfile.NamedTemporaryFile(delete=False, dir=srcpath) as tfile:
            srcfile = tfile.name

        # Create a tmp folder
        dstpath = tempfile.mkdtemp()

        # Set the destination filename
        srcpath_basename = os.path.basename(srcpath)
        dstfile = os.path.join(dstpath, srcpath_basename, os.path.basename(srcfile))
        # Make sure the source file and destination folder exist and the
        # destination file doesn't yet exist
        assert os.path.isdir(srcpath)
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert not os.path.exists(dstfile)

        # Check if mackup can copy it
        utils.copy(srcpath, dstfile)
        assert os.path.isdir(srcpath)
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert os.path.exists(dstfile)

        # Let's clean up
        utils.delete(srcpath)
        utils.delete(dstpath)

    def test_copy_dir_that_exists(self):
        """Copies a directory recursively to an existing destination."""
        # Create a source and a destination tmp folders
        src_folder = tempfile.mkdtemp()
        dst_folder = tempfile.mkdtemp()

        # Create a folder inside the source folder
        src_subfolder = tempfile.mkdtemp(dir=src_folder)

        # Create the same subfolder inside the destination folder
        src_subfolder_name = os.path.basename(src_subfolder)
        dst_subfolder = os.path.join(dst_folder, src_subfolder_name)
        os.mkdir(dst_subfolder)

        # Create a tmp file in the src subfolder
        with tempfile.NamedTemporaryFile(delete=False, dir=src_subfolder) as src_file:
            src_file_name = src_file.name

        # Set the destination filename
        dst_file = os.path.join(dst_subfolder, os.path.basename(src_file_name))

        # Make sure the source file and destination folder exist and the
        # destination file doesn't yet exist
        assert os.path.isdir(src_folder)
        assert os.path.isdir(src_subfolder)
        assert os.path.isfile(src_file_name)
        assert os.path.isdir(dst_folder)
        assert os.path.isdir(dst_subfolder)
        assert not os.path.exists(dst_file)

        # Check if mackup can copy it
        utils.copy(src_folder, dst_folder)
        assert os.path.isdir(src_folder)
        assert os.path.isdir(src_subfolder)
        assert os.path.isfile(src_file_name)
        assert os.path.isdir(dst_folder)
        assert os.path.isdir(dst_subfolder)
        assert os.path.exists(dst_file)

        # Let's clean up
        utils.delete(src_folder)
        utils.delete(dst_folder)

    def test_copy_dir_skips_sockets_and_named_pipes(self):
        """The rest of the folder is copied, and each skipped file is reported."""
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "src")
            dst = os.path.join(tmp, "dst")
            subfolder = os.path.join(src, "subfolder")
            os.makedirs(subfolder)
            for folder in (src, subfolder):
                with open(os.path.join(folder, "config"), "w") as config:
                    config.write("my settings")
            special_files = [
                os.path.join(src, "socket"),
                os.path.join(src, "link_to_socket"),
                os.path.join(subfolder, "pipe"),
            ]
            with socket.socket(socket.AF_UNIX) as sock:
                sock.bind(special_files[0])
            os.symlink(special_files[0], special_files[1])
            os.mkfifo(special_files[2])

            with patch("builtins.print") as mock_print:
                utils.copy(src, dst)

            assert sorted(os.listdir(dst)) == ["config", "subfolder"]
            assert os.listdir(os.path.join(dst, "subfolder")) == ["config"]
            output = "\n".join(call.args[0] for call in mock_print.call_args_list)
            for special_file in special_files:
                assert f"skipping {special_file}," in output

    def test_link_file(self):
        # Create a tmp file
        with tempfile.NamedTemporaryFile(delete=False) as tfile:
            srcfile = tfile.name

        # Create a tmp folder
        dstpath = tempfile.mkdtemp()
        # Set the destination filename
        dstfile = os.path.join(dstpath, "subfolder", os.path.basename(srcfile))

        # Make sure the source file and destination folder exist and the
        # destination file doesn't yet exist
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert not os.path.exists(dstfile)

        # Check if mackup can link it and the link points to the correct place
        utils.link(srcfile, dstfile)
        assert os.path.isfile(srcfile)
        assert os.path.isdir(dstpath)
        assert os.path.exists(dstfile)
        assert os.readlink(dstfile) == srcfile

        # Let's clean up
        utils.delete(srcfile)
        utils.delete(dstpath)

    def test_chmod_file(self):
        # Create a tmp file
        with tempfile.NamedTemporaryFile(delete=False) as tfile:
            file_name = tfile.name

        # Create a tmp directory with a sub folder
        dir_name = tempfile.mkdtemp()
        nested_dir = tempfile.mkdtemp(dir=dir_name)

        # # File Tests

        # Change the tmp file stats to S_IWRITE (200), write access only
        os.chmod(file_name, stat.S_IWRITE)
        assert convert_to_octal(file_name) == "200"

        # Check to make sure that utils.chmod changes the bits to 600,
        # which is read and write access for the owner
        utils.chmod(file_name)
        assert convert_to_octal(file_name) == "600"

        # # Directory Tests

        # Change the tmp folder stats to S_IREAD (400), read access only
        os.chmod(dir_name, stat.S_IREAD)
        assert convert_to_octal(dir_name) == "400"

        # Check to make sure that utils.chmod changes the bits of all
        # directories to 700, which is read, write, and execute access for the
        # owner
        utils.chmod(dir_name)
        assert convert_to_octal(dir_name) == "700"
        assert convert_to_octal(nested_dir) == "700"

        # Use an "unsupported file type". In this case, /dev/null
        with pytest.raises(ValueError, match="Unsupported file type"):
            utils.chmod(os.devnull)

        # # Orphaned symlink test

        # An orphaned symlink (e.g. a link restored before its target) is
        # listed by os.walk but can't be followed by os.chmod. utils.chmod
        # must skip it instead of crashing with FileNotFoundError.
        link_target = os.path.join(nested_dir, "orphaned_target")
        link_name = os.path.join(dir_name, "orphaned_link")
        os.symlink(link_target, link_name)
        assert not os.path.exists(link_target)
        assert os.path.islink(link_name)

        # This used to raise FileNotFoundError
        utils.chmod(dir_name)

        # # Let's clean up
        utils.delete(file_name)
        utils.delete(dir_name)

    def test_error(self):
        test_string = "Hello World"
        with pytest.raises(SystemExit):
            utils.error(test_string)

    def test_failed_backup_location(self):
        """
        Tests for the error that should occur if the backup folder cannot be
        found for Dropbox and Google
        """
        # Hack to make our home folder some temporary folder
        temp_home = tempfile.mkdtemp()
        utils.os.environ["HOME"] = temp_home

        # Check for the missing Dropbox folder
        assert not os.path.exists(os.path.join(temp_home, ".dropbox/host.db"))
        with pytest.raises(SystemExit):
            utils.get_dropbox_folder_location()

        # Check for the missing Google Drive folder
        assert not os.path.exists(
            os.path.join(
                temp_home, "Library/Application Support/Google/Drive/sync_config.db",
            ),
        )
        with pytest.raises(SystemExit):
            utils.get_google_drive_folder_location()

    def test_dropbox_folder_location_with_malformed_host_db(self):
        """Malformed Dropbox host.db should fail with a user-facing error."""
        with tempfile.TemporaryDirectory() as temp_home, patch.dict(
            os.environ, {"HOME": temp_home},
        ):
            host_db_path = os.path.join(temp_home, ".dropbox", "host.db")
            os.makedirs(os.path.dirname(host_db_path), exist_ok=True)
            with open(host_db_path, "w") as f:
                f.write("malformed-content-without-base64-path")

            with pytest.raises(SystemExit):
                utils.get_dropbox_folder_location()

    def test_dropbox_folder_location_with_invalid_base64(self):
        """Invalid base64 in Dropbox host.db should fail with a user-facing error."""
        with tempfile.TemporaryDirectory() as temp_home, patch.dict(
            os.environ, {"HOME": temp_home},
        ):
            host_db_path = os.path.join(temp_home, ".dropbox", "host.db")
            os.makedirs(os.path.dirname(host_db_path), exist_ok=True)
            with open(host_db_path, "w") as f:
                f.write("first-field invalid-base64-!@#$")

            with pytest.raises(SystemExit):
                utils.get_dropbox_folder_location()

    def test_google_drive_folder_location_with_missing_path_entry(self):
        """Google Drive DB without local_sync_root_path should fail cleanly."""
        with tempfile.TemporaryDirectory() as temp_home, patch.dict(
            os.environ, {"HOME": temp_home},
        ):
            gdrive_db = os.path.join(
                temp_home, "Library/Application Support/Google/Drive/sync_config.db",
            )
            os.makedirs(os.path.dirname(gdrive_db), exist_ok=True)

            con = sqlite3.connect(gdrive_db)
            cur = con.cursor()
            cur.execute("CREATE TABLE data (entry_key TEXT, data_value TEXT)")
            cur.execute(
                "INSERT INTO data (entry_key, data_value) VALUES (?, ?)",
                ("another_key", "/tmp/whatever"),
            )
            con.commit()
            con.close()

            with pytest.raises(SystemExit):
                utils.get_google_drive_folder_location()

    def test_google_drive_folder_location_uses_user_default_db(self):
        """Read Google Drive location from user_default sync DB when present."""
        with tempfile.TemporaryDirectory() as temp_home, patch.dict(
            os.environ, {"HOME": temp_home},
        ):
            gdrive_db = os.path.join(
                temp_home,
                "Library/Application Support/Google/Drive/user_default/sync_config.db",
            )
            os.makedirs(os.path.dirname(gdrive_db), exist_ok=True)

            expected_path = os.path.join(temp_home, "Google Drive")
            con = sqlite3.connect(gdrive_db)
            cur = con.cursor()
            cur.execute("CREATE TABLE data (entry_key TEXT, data_value TEXT)")
            cur.execute(
                "INSERT INTO data (entry_key, data_value) VALUES (?, ?)",
                ("local_sync_root_path", expected_path),
            )
            con.commit()
            con.close()

            assert utils.get_google_drive_folder_location() == expected_path

    def test_is_process_running(self):
        # A pgrep that has one letter and a wildcard will always return id 1
        assert utils.is_process_running("a*")
        assert not utils.is_process_running("some imaginary process")

    def test_can_file_be_synced_on_current_platform(self):
        # Any file path will do, even if it doesn't exist
        path = "some/file"

        # Force the Mac OSX Test using mock
        with patch.object(
            utils.platform, "system", return_value=utils.constants.PLATFORM_DARWIN,
        ):
            assert utils.can_file_be_synced_on_current_platform(path)

        # Force the Linux Test using mock
        with patch.object(
            utils.platform, "system", return_value=utils.constants.PLATFORM_LINUX,
        ):
            assert utils.can_file_be_synced_on_current_platform(path)

            # Try to use the library path on Linux, which shouldn't work
            path = os.path.join(os.environ["HOME"], "Library/")
            assert not utils.can_file_be_synced_on_current_platform(path)


@unittest.skipUnless(platform.system() == "Darwin", "ACLs are tested on macOS only")
class TestDeleteWithACLs(unittest.TestCase):
    def setUp(self):
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        self.tmpdir = tmpdir.name
        self.folder = os.path.join(self.tmpdir, "folder")
        os.mkdir(self.folder)

    def add_acl(self, acl, path):
        subprocess.check_call(["/bin/chmod", "+a", f"everyone deny {acl}", path])

    def add_file(self, *names):
        path = os.path.join(self.folder, *names)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w"):
            pass
        self.add_acl("delete", path)

    def check_folder_is_deleted(self):
        delete_or_time_out(self.folder)
        assert not os.path.lexists(self.folder)

    def test_files_and_folders(self):
        self.add_file("subfolder", "file")
        self.add_acl("delete,delete_child", os.path.join(self.folder, "subfolder"))
        self.add_acl("delete", self.folder)
        self.check_folder_is_deleted()

    def test_named_pipe_with_inherited_acl(self):
        self.add_acl("delete,delete_child,file_inherit", self.folder)
        os.mkfifo(os.path.join(self.folder, "pipe"))
        self.check_folder_is_deleted()

    def test_folder_that_denies_search(self):
        self.add_file("subfolder", "file")
        self.add_file("subfolder", "deep", "file")
        self.add_acl("search", os.path.join(self.folder, "subfolder"))
        self.check_folder_is_deleted()

    def test_path_longer_than_the_system_limit(self):
        # Wrap the folder in other ones, as a path that long can't be opened
        self.add_file("file")
        wrapper = os.path.join(self.tmpdir, "wrapper")
        for _ in range(8):
            os.mkdir(wrapper)
            os.rename(self.folder, os.path.join(wrapper, "x" * 200))
            os.rename(wrapper, self.folder)
        self.check_folder_is_deleted()

    def test_link_target_is_left_alone(self):
        target = os.path.join(self.tmpdir, "target")
        pipe = os.path.join(target, "pipe")
        os.mkdir(target)
        os.mkfifo(pipe)
        self.add_acl("delete", target)

        # Delete a folder with a link in it, then a link itself
        os.symlink(target, os.path.join(self.folder, "link"))
        self.check_folder_is_deleted()
        os.symlink(target, self.folder)
        self.check_folder_is_deleted()

        assert os.path.exists(pipe)
        acls = subprocess.check_output(["/bin/ls", "-lde", target], text=True)
        assert "everyone deny delete" in acls
        subprocess.check_call(["/bin/chmod", "-N", target])
