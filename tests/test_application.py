import os
import shutil
import socket
import sys
import tempfile
import unittest
from io import StringIO
from unittest.mock import Mock, patch

from mackup.application import ApplicationProfile
from mackup.mackup import Mackup


class TestApplicationProfile(unittest.TestCase):
    def setUp(self):
        """Set up test fixtures."""
        # Create a mock Mackup instance
        self.mock_mackup = Mock(spec=Mackup)
        self.mock_mackup.mackup_folder = tempfile.mkdtemp()

        # Create a temporary home directory
        self.temp_home = tempfile.mkdtemp()

        # Save original HOME and set it to temp directory
        self.original_home = os.environ.get("HOME")
        os.environ["HOME"] = self.temp_home

        # Define test files
        self.test_files = {".testfile", ".testfolder"}

        # Create the ApplicationProfile instance
        self.app_profile = ApplicationProfile(
            mackup=self.mock_mackup,
            files=self.test_files,
            dry_run=False,
            verbose=False,
        )

    def tearDown(self):
        """Clean up test fixtures."""
        # Restore original HOME
        if self.original_home:
            os.environ["HOME"] = self.original_home
        else:
            del os.environ["HOME"]

        # Clean up temporary directories
        if os.path.exists(self.temp_home):
            shutil.rmtree(self.temp_home)
        if os.path.exists(self.mock_mackup.mackup_folder):
            shutil.rmtree(self.mock_mackup.mackup_folder)

    def test_copy_files_to_mackup_folder_permission_error(self):
        """Test PermissionError handling in copy_files_to_mackup_folder."""
        # Create a test file in the home directory
        test_file = ".testfile"
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the actual file
        with open(home_filepath, "w") as f:
            f.write("test content")

        # Patch utils.copy to raise PermissionError
        with patch("mackup.application.utils.copy") as mock_copy:
            mock_copy.side_effect = PermissionError("Permission denied")

            # Capture stdout to verify the error message
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was called
            mock_copy.assert_called_once()

            # Verify that the error message was printed
            output = captured_output.getvalue()
            assert "Error: Unable to copy file" in output
            assert "permission issue" in output
            assert home_filepath in output

    def test_files_are_sorted_for_deterministic_processing(self):
        """Application files should always be processed in sorted order."""
        unsorted_files = {"z-last", "a-first", "m-middle"}
        app_profile = ApplicationProfile(
            mackup=self.mock_mackup,
            files=unsorted_files,
            dry_run=False,
            verbose=False,
        )
        assert app_profile.files == ["a-first", "m-middle", "z-last"]

    def test_copy_files_to_mackup_folder_permission_error_verbose(self):
        """Test PermissionError handling in copy_files_to_mackup_folder verbose."""
        # Create a verbose ApplicationProfile
        app_profile_verbose = ApplicationProfile(
            mackup=self.mock_mackup,
            files=self.test_files,
            dry_run=False,
            verbose=True,
        )

        # Create a test file in the home directory
        test_file = ".testfile"
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the actual file
        with open(home_filepath, "w") as f:
            f.write("test content")

        # Patch utils.copy to raise PermissionError
        with patch("mackup.application.utils.copy") as mock_copy:
            mock_copy.side_effect = PermissionError("Permission denied")

            # Capture stdout to verify the error message
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            app_profile_verbose.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was called
            mock_copy.assert_called_once()

            # Verify that the verbose backing up message and error message were printed
            output = captured_output.getvalue()
            assert "Backing up" in output
            assert "Error: Unable to copy file" in output
            assert "permission issue" in output

    def test_copy_files_from_mackup_folder_permission_error(self):
        """Test PermissionError handling in copy_files_from_mackup_folder."""
        # Create a test file in the mackup directory
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)

        # Create the actual file
        with open(mackup_filepath, "w") as f:
            f.write("test content")

        # Patch utils.copy to raise PermissionError
        with patch("mackup.application.utils.copy") as mock_copy:
            mock_copy.side_effect = PermissionError("Permission denied")

            # Capture stdout to verify the error message
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.copy_files_from_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was called
            mock_copy.assert_called_once()

            # Verify that the error message was printed
            output = captured_output.getvalue()
            assert "Error: Unable to copy file" in output
            assert "permission issue" in output
            assert mackup_filepath in output

    def test_copy_files_from_mackup_folder_permission_error_verbose(self):
        """Test PermissionError handling in copy_files_from_mackup_folder verbose."""
        # Create a verbose ApplicationProfile
        app_profile_verbose = ApplicationProfile(
            mackup=self.mock_mackup,
            files=self.test_files,
            dry_run=False,
            verbose=True,
        )

        # Create a test file in the mackup directory
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)

        # Create the actual file
        with open(mackup_filepath, "w") as f:
            f.write("test content")

        # Patch utils.copy to raise PermissionError
        with patch("mackup.application.utils.copy") as mock_copy:
            mock_copy.side_effect = PermissionError("Permission denied")

            # Capture stdout to verify the error message
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            app_profile_verbose.copy_files_from_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was called
            mock_copy.assert_called_once()

            # Verify that the verbose recovering message and error message were printed
            output = captured_output.getvalue()
            assert "Recovering" in output
            assert "Error: Unable to copy file" in output
            assert "permission issue" in output

    def test_copy_files_to_mackup_folder_with_directory_permission_error(self):
        """Test PermissionError with a directory in copy_files_to_mackup_folder."""
        # Create a test directory in the home directory
        test_dir = ".testfolder"
        home_dirpath = os.path.join(self.temp_home, test_dir)
        os.makedirs(home_dirpath)

        # Create a file inside the directory
        with open(os.path.join(home_dirpath, "testfile.txt"), "w") as f:
            f.write("test content")

        # Patch utils.copy to raise PermissionError
        with patch("mackup.application.utils.copy") as mock_copy:
            mock_copy.side_effect = PermissionError("Permission denied for directory")

            # Capture stdout to verify the error message
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was called
            mock_copy.assert_called_once()

            # Verify that the error message was printed
            output = captured_output.getvalue()
            assert "Error: Unable to copy file" in output
            assert "permission issue" in output
            assert home_dirpath in output

    def test_copy_files_from_mackup_folder_with_directory_permission_error(self):
        """Test PermissionError with a directory in copy_files_from_mackup_folder."""
        # Create a test directory in the mackup directory
        test_dir = ".testfolder"
        mackup_dirpath = os.path.join(self.mock_mackup.mackup_folder, test_dir)
        os.makedirs(mackup_dirpath)

        # Create a file inside the directory
        with open(os.path.join(mackup_dirpath, "testfile.txt"), "w") as f:
            f.write("test content")

        # Patch utils.copy to raise PermissionError
        with patch("mackup.application.utils.copy") as mock_copy:
            mock_copy.side_effect = PermissionError("Permission denied for directory")

            # Capture stdout to verify the error message
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.copy_files_from_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was called
            mock_copy.assert_called_once()

            # Verify that the error message was printed
            output = captured_output.getvalue()
            assert "Error: Unable to copy file" in output
            assert "permission issue" in output
            assert mackup_dirpath in output

    def test_copy_files_to_mackup_folder_dry_run_no_permission_error(self):
        """Test dry_run mode doesn't trigger PermissionError in backup."""
        # Create a dry_run ApplicationProfile
        app_profile_dry = ApplicationProfile(
            mackup=self.mock_mackup,
            files=self.test_files,
            dry_run=True,
            verbose=False,
        )

        # Create a test file in the home directory
        test_file = ".testfile"
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the actual file
        with open(home_filepath, "w") as f:
            f.write("test content")

        # Patch utils.copy - it should NOT be called in dry_run mode
        with patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            app_profile_dry.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was NOT called (dry_run mode)
            mock_copy.assert_not_called()

            # Verify that the backing up message was printed
            output = captured_output.getvalue()
            assert "Backing up" in output

    def test_copy_files_from_mackup_folder_dry_run_no_permission_error(self):
        """Test dry_run mode doesn't trigger PermissionError in restore."""
        # Create a dry_run ApplicationProfile
        app_profile_dry = ApplicationProfile(
            mackup=self.mock_mackup,
            files=self.test_files,
            dry_run=True,
            verbose=False,
        )

        # Create a test file in the mackup directory
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)

        # Create the actual file
        with open(mackup_filepath, "w") as f:
            f.write("test content")

        # Patch utils.copy - it should NOT be called in dry_run mode
        with patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            app_profile_dry.copy_files_from_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy was NOT called (dry_run mode)
            mock_copy.assert_not_called()

            # Verify that the recovering message was printed
            output = captured_output.getvalue()
            assert "Recovering" in output

    def test_copy_files_to_mackup_folder_decline_replace_skips_copy(self):
        """Test backup does not overwrite when user declines replacement."""
        test_file = ".testfile"
        home_filepath = os.path.join(self.temp_home, test_file)
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)

        with open(home_filepath, "w") as f:
            f.write("home content")
        with open(mackup_filepath, "w") as f:
            f.write("existing backup")

        with patch("mackup.application.utils.confirm", return_value=False), \
             patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            self.app_profile.copy_files_to_mackup_folder()

            mock_delete.assert_not_called()
            mock_copy.assert_not_called()

        with open(mackup_filepath) as f:
            assert f.read() == "existing backup"

    def test_copy_files_from_mackup_folder_decline_replace_skips_copy(self):
        """Test restore does not overwrite when user declines replacement."""
        test_file = ".testfile"
        home_filepath = os.path.join(self.temp_home, test_file)
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)

        with open(home_filepath, "w") as f:
            f.write("existing home")
        with open(mackup_filepath, "w") as f:
            f.write("backup content")

        with patch("mackup.application.utils.confirm", return_value=False), \
             patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            self.app_profile.copy_files_from_mackup_folder()

            mock_delete.assert_not_called()
            mock_copy.assert_not_called()

        with open(home_filepath) as f:
            assert f.read() == "existing home"

    def test_link_uninstall_mackup_not_a_link(self):
        """Test link_uninstall skips when home file is not a symbolic link."""
        # Create a test file in the mackup directory (regular file, not a link)
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the mackup file as a regular file
        with open(mackup_filepath, "w") as f:
            f.write("mackup content")

        # Create the home file as a regular file (not a link)
        with open(home_filepath, "w") as f:
            f.write("home content")

        # Patch utils.delete and utils.copy
        with patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.link_uninstall()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that delete and copy were NOT called
            mock_delete.assert_not_called()
            mock_copy.assert_not_called()

            # Verify that the warning message was printed
            output = captured_output.getvalue()
            assert "Warning: the file in your home" in output
            assert "does not point to the original file" in output
            assert mackup_filepath in output
            assert home_filepath in output
            assert "skipping" in output

    def test_link_uninstall_mackup_points_to_wrong_target(self):
        """Test link_uninstall skips when home link points to wrong target."""
        # Create a test file
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the mackup file
        with open(mackup_filepath, "w") as f:
            f.write("mackup content")

        # Create a different target file
        wrong_target = os.path.join(self.temp_home, ".wrongtarget")
        with open(wrong_target, "w") as f:
            f.write("wrong target content")

        # Create the home file as a symbolic link pointing to the wrong target
        os.symlink(wrong_target, home_filepath)

        # Patch utils.delete and utils.copy
        with patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.link_uninstall()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that delete and copy were NOT called
            mock_delete.assert_not_called()
            mock_copy.assert_not_called()

            # Verify that the warning message was printed
            output = captured_output.getvalue()
            assert "Warning: the file in your home" in output
            assert "does not point to the original file" in output
            assert mackup_filepath in output
            assert home_filepath in output
            assert "skipping" in output

    def test_link_uninstall_mackup_points_correctly(self):
        """Test link_uninstall proceeds when home link points to mackup file."""
        # Create a test file
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the mackup file first
        with open(mackup_filepath, "w") as f:
            f.write("mackup content")

        # Create the home file as a symbolic link pointing to the mackup file
        os.symlink(mackup_filepath, home_filepath)

        # Patch utils.delete and utils.copy
        with patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.link_uninstall()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that delete and copy WERE called (normal operation)
            mock_delete.assert_called_once_with(home_filepath)
            mock_copy.assert_called_once_with(mackup_filepath, home_filepath)

            # Verify that the reverting message was printed (not warning)
            output = captured_output.getvalue()
            assert "Reverting" in output
            assert "Warning" not in output

    def test_copy_files_to_mackup_folder_skips_already_linked_files(self):
        """Test that backup skips files already linked from link install."""
        # Create a test file
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the mackup file first (simulating link install)
        with open(mackup_filepath, "w") as f:
            f.write("mackup content")

        # Create the home file as a symbolic link pointing to the mackup file
        # (simulating what link install does)
        os.symlink(mackup_filepath, home_filepath)

        # Patch utils.delete and utils.copy
        with patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that delete and copy were NOT called (should skip)
            mock_delete.assert_not_called()
            mock_copy.assert_not_called()

            # Verify that the skipping message was NOT printed (non-verbose)
            output = captured_output.getvalue()
            assert "Backing up" not in output

        # Verify the symlink still exists and points to mackup file
        assert os.path.islink(home_filepath)
        assert os.path.samefile(home_filepath, mackup_filepath)

        # Verify the mackup file still exists with original content
        assert os.path.exists(mackup_filepath)
        with open(mackup_filepath) as f:
            assert f.read() == "mackup content"


    def test_copy_files_to_mackup_folder_skips_already_linked_files_verbose(self):
        """Test backup skips files already linked with verbose mode."""
        # Create a verbose ApplicationProfile
        app_profile_verbose = ApplicationProfile(
            mackup=self.mock_mackup,
            files=self.test_files,
            dry_run=False,
            verbose=True,
        )

        # Create a test file
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create the mackup file first (simulating link install)
        with open(mackup_filepath, "w") as f:
            f.write("mackup content")

        # Create the home file as a symbolic link pointing to the mackup file
        # (simulating what link install does)
        os.symlink(mackup_filepath, home_filepath)

        # Patch utils.delete and utils.copy
        with patch("mackup.application.utils.delete") as mock_delete, \
             patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            app_profile_verbose.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that delete and copy were NOT called (should skip)
            mock_delete.assert_not_called()
            mock_copy.assert_not_called()

            # Verify that the skipping message WAS printed (verbose mode)
            output = captured_output.getvalue()
            assert "Skipping" in output
            assert "already linked to" in output
            assert home_filepath in output
            assert mackup_filepath in output

        # Verify the symlink still exists and points to mackup file
        assert os.path.islink(home_filepath)
        assert os.path.samefile(home_filepath, mackup_filepath)

        # Verify the mackup file still exists with original content
        assert os.path.exists(mackup_filepath)
        with open(mackup_filepath) as f:
            assert f.read() == "mackup content"


    def test_copy_files_to_mackup_folder_backs_up_symlink_to_different_location(self):
        """Test that backup still works for symlinks pointing elsewhere (not mackup)."""
        # Create a test file
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)

        # Create a different target file (not in mackup folder)
        other_target = os.path.join(self.temp_home, ".otherlocation")
        with open(other_target, "w") as f:
            f.write("other content")

        # Create the home file as a symbolic link pointing to different location
        os.symlink(other_target, home_filepath)

        # Patch utils.copy (no mackup file exists, so confirm won't be called)
        with patch("mackup.application.utils.copy") as mock_copy:
            # Capture stdout
            captured_output = StringIO()
            sys.stdout = captured_output

            # Call the method
            self.app_profile.copy_files_to_mackup_folder()

            # Restore stdout
            sys.stdout = sys.__stdout__

            # Verify that copy WAS called (should backup symlinks to other locations)
            mock_copy.assert_called_once_with(home_filepath, mackup_filepath)

            # Verify that the backing up message was printed
            output = captured_output.getvalue()
            assert "Backing up" in output

    def _make_broken_home_link(self):
        """Create a valid mackup backup and a home symlink whose target is gone."""
        test_file = ".testfile"
        mackup_filepath = os.path.join(self.mock_mackup.mackup_folder, test_file)
        home_filepath = os.path.join(self.temp_home, test_file)
        with open(mackup_filepath, "w") as f:
            f.write("mackup content")
        os.symlink(os.path.join(self.temp_home, ".missing"), home_filepath)
        self.app_profile.files = [test_file]
        return mackup_filepath, home_filepath

    def test_link_dry_run_with_broken_home_symlink(self):
        """link --dry-run must not crash when the home path is a broken symlink."""
        _, home_filepath = self._make_broken_home_link()
        self.app_profile.dry_run = True

        with patch("mackup.application.utils.link") as mock_link:
            self.app_profile.link()

        mock_link.assert_not_called()
        assert os.path.islink(home_filepath)

    def test_link_replaces_broken_home_symlink_when_confirmed(self):
        """link replaces a broken home symlink with a link to the backup."""
        mackup_filepath, home_filepath = self._make_broken_home_link()

        with patch("mackup.application.utils.confirm", return_value=True) as confirm:
            self.app_profile.link()

        confirm.assert_called_once()
        assert os.path.samefile(mackup_filepath, home_filepath)

    def test_link_keeps_broken_home_symlink_when_declined(self):
        """link leaves a broken home symlink alone if the user declines."""
        _, home_filepath = self._make_broken_home_link()

        with patch("mackup.application.utils.confirm", return_value=False):
            self.app_profile.link()

        assert os.path.islink(home_filepath)
        assert not os.path.exists(home_filepath)

    def _make_folder_with_socket(self, parent):
        """Create a folder with a socket and a file, and a file to process next."""
        self.app_profile.files = [".testfolder", ".testnext"]
        folder = os.path.join(parent, ".testfolder")
        os.mkdir(folder)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.bind(os.path.join(folder, "socket"))
        for filepath in (
            os.path.join(folder, "config"),
            os.path.join(parent, ".testnext"),
        ):
            with open(filepath, "w") as f:
                f.write("my settings")

    def _assert_copied_without_socket(self, parent):
        """The socket is skipped, and the files are all there."""
        assert os.listdir(os.path.join(parent, ".testfolder")) == ["config"]
        assert os.path.isfile(os.path.join(parent, ".testnext"))

    def test_copy_files_to_mackup_folder_skips_socket(self):
        """backup copies everything but the socket."""
        self._make_folder_with_socket(self.temp_home)

        self.app_profile.copy_files_to_mackup_folder()

        self._assert_copied_without_socket(self.mock_mackup.mackup_folder)

    def test_copy_files_from_mackup_folder_skips_socket(self):
        """restore copies everything but the socket."""
        self._make_folder_with_socket(self.mock_mackup.mackup_folder)

        self.app_profile.copy_files_from_mackup_folder()

        self._assert_copied_without_socket(self.temp_home)

    def test_link_install_skips_socket(self):
        """link install moves everything but the socket, and links it."""
        self._make_folder_with_socket(self.temp_home)

        self.app_profile.link_install()

        self._assert_copied_without_socket(self.mock_mackup.mackup_folder)
        for filename in self.app_profile.files:
            assert os.path.islink(os.path.join(self.temp_home, filename))

    def test_link_uninstall_skips_socket(self):
        """link uninstall copies back everything but the socket."""
        self._make_folder_with_socket(self.mock_mackup.mackup_folder)
        for filename in self.app_profile.files:
            os.symlink(
                os.path.join(self.mock_mackup.mackup_folder, filename),
                os.path.join(self.temp_home, filename),
            )

        self.app_profile.link_uninstall()

        self._assert_copied_without_socket(self.temp_home)
        for filename in self.app_profile.files:
            assert not os.path.islink(os.path.join(self.temp_home, filename))


if __name__ == "__main__":
    unittest.main()
