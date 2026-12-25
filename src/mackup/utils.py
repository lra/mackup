"""System static utilities being used by the modules."""

import base64
import binascii
import os
import platform
import shutil
import sqlite3
import stat
import subprocess
import sys
from typing import NoReturn

from . import constants

# Flag that controls how user confirmation works.
# If True, the user wants to say "yes" to everything.
FORCE_YES: bool = False
# If True, the user wants to say "no" to everything.
FORCE_NO: bool = False

# Flag that control if mackup can be run as root
CAN_RUN_AS_ROOT: bool = False


def confirm(question: str) -> bool:
    """
    Ask the user if he really wants something to happen.

    Args:
        question(str): What can happen

    Returns:
        (boolean): Confirmed or not
    """
    if FORCE_YES:
        return True
    if FORCE_NO:
        return False

    while True:
        answer: str = input(question + " <Yes|No> ").lower()

        if answer in {"yes", "y"}:
            confirmed: bool = True
            break
        if answer in {"no", "n"}:
            confirmed = False
            break

    return confirmed


def delete(filepath: str) -> None:
    """
    Delete the given file, directory or link.

    It Should support undelete later on.

    Args:
        filepath (str): Absolute full path to a file. e.g. /path/to/file
    """
    # On macOS, removing the ACLs waits forever on a named pipe. Everything here is
    # about to be deleted, so delete the named pipes first
    delete_named_pipes(filepath)

    # Some files have ACLs, let's remove them recursively
    remove_acl(filepath)

    # Some files have immutable attributes, let's remove them recursively
    remove_immutable_attribute(filepath)

    # Finally remove the files and folders
    if os.path.isfile(filepath) or os.path.islink(filepath):
        os.remove(filepath)
    elif os.path.isdir(filepath):
        shutil.rmtree(filepath)


def ignore_sockets_and_named_pipes(folder: str, names: list[str]) -> set[str]:
    """
    List the sockets and named pipes of a folder, to be ignored by a copy.

    They hold no data and can't be copied. The application that uses them creates
    them again.

    Args:
        folder (str): Folder being copied
        names (list): Names of the files and folders it contains

    Returns:
        (set): Names of the sockets and named pipes
    """
    ignored: set[str] = set()

    for name in names:
        filepath = os.path.join(folder, name)
        try:
            mode = os.stat(filepath).st_mode
        except OSError:
            # e.g. a broken link, let the copy handle it
            continue
        if stat.S_ISSOCK(mode) or stat.S_ISFIFO(mode):
            print(f"Warning: skipping {filepath}, it is a socket or a named pipe")
            ignored.add(name)

    return ignored


def copy(src: str, dst: str) -> None:
    """
    Copy a file or a folder (recursively) from src to dst.

    The sockets and named pipes of a folder are skipped.

    For the sake of simplicity, both src and dst must be absolute path and must
    include the filename of the file or folder.
    Also do not include any trailing slash.

    e.g. copy('/path/to/src_file', '/path/to/dst_file')
    or copy('/path/to/src_folder', '/path/to/dst_folder')

    But not: copy('/path/to/src_file', 'path/to/')
    or copy('/path/to/src_folder/', '/path/to/dst_folder')

    Args:
        src (str): Source file or folder
        dst (str): Destination file or folder
    """
    assert isinstance(src, str)
    assert os.path.exists(src)
    assert isinstance(dst, str)

    # Create the path to the dst file if it does not exist
    abs_path = os.path.dirname(os.path.abspath(dst))
    if not os.path.isdir(abs_path):
        os.makedirs(abs_path)

    # We need to copy a single file
    if os.path.isfile(src):
        # Copy the src file to dst
        shutil.copy(src, dst)

    # We need to copy a whole folder
    elif os.path.isdir(src):
        shutil.copytree(
            src,
            dst,
            ignore=ignore_sockets_and_named_pipes,
            copy_function=shutil.copy,
            dirs_exist_ok=True,
        )

    # What the heck is this?
    else:
        raise ValueError(f"Unsupported file: {src}")

    # Set the good mode to the file or folder recursively
    chmod(dst)


def link(target: str, link_to: str) -> None:
    """
    Create a link to a target file or a folder.

    For the sake of simplicity, both target and link_to must be absolute path and must
    include the filename of the file or folder.
    Also do not include any trailing slash.

    e.g. link('/path/to/file', '/path/to/link')

    But not: link('/path/to/file', 'path/to/')
    or link('/path/to/folder/', '/path/to/link')

    Args:
        target (str): file or folder the link will point to
        link_to (str): Link to create
    """
    assert isinstance(target, str)
    assert os.path.exists(target)
    assert isinstance(link_to, str)

    # Create the path to the link if it does not exist
    abs_path = os.path.dirname(os.path.abspath(link_to))
    if not os.path.isdir(abs_path):
        os.makedirs(abs_path)

    # Make sure the file or folder recursively has the good mode
    chmod(target)

    # Create the link to target
    os.symlink(target, link_to)


def chmod(target: str) -> None:
    """
    Recursively set the chmod for files to 0600 and 0700 for folders.

    It's ok unless we need something more specific.

    Args:
        target (str): Root file or folder
    """
    assert isinstance(target, str)
    assert os.path.exists(target)

    file_mode = stat.S_IRUSR | stat.S_IWUSR
    folder_mode = stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR

    # Remove the immutable attribute recursively if there is one
    remove_immutable_attribute(target)

    if os.path.isfile(target):
        os.chmod(target, file_mode)

    elif os.path.isdir(target):
        # chmod the root item
        os.chmod(target, folder_mode)

        # chmod recursively in the folder it it's one
        for root, dirs, files in os.walk(target):
            for cur_dir in dirs:
                os.chmod(os.path.join(root, cur_dir), folder_mode)
            for cur_file in files:
                fullpath = os.path.join(root, cur_file)
                try:
                    os.chmod(fullpath, file_mode)
                except FileNotFoundError:
                    # A broken symlink (e.g. a link restored before its
                    # target) is listed by os.walk but can't be followed by
                    # os.chmod. Skip it instead of crashing; re-raise for
                    # real missing regular files.
                    if os.path.islink(fullpath):
                        continue
                    raise

    else:
        raise ValueError(f"Unsupported file type: {target}")


def error(message: str) -> NoReturn:
    """
    Throw an error with the given message and immediately quit.

    Args:
        message(str): The message to display.
    """
    fail: str = "\033[91m"
    end: str = "\033[0m"
    sys.exit(fail + f"Error: {message}" + end)


def get_dropbox_folder_location() -> str:
    """
    Try to locate the Dropbox folder.

    Returns:
        (str) Full path to the current Dropbox folder
    """
    host_db_path = os.path.join(os.environ["HOME"], ".dropbox/host.db")
    min_host_db_fields = 2
    try:
        with open(host_db_path) as f_hostdb:
            data = f_hostdb.read().split()
        if len(data) < min_host_db_fields:
            raise ValueError("Malformed Dropbox host.db")
        dropbox_home = base64.b64decode(data[1], validate=True).decode()
    except (
        OSError,
        ValueError,
        binascii.Error,
        UnicodeEncodeError,
        UnicodeDecodeError,
    ):
        error(constants.ERROR_UNABLE_TO_FIND_STORAGE.format(provider="Dropbox install"))

    return dropbox_home


def get_google_drive_folder_location() -> str:
    """
    Try to locate the Google Drive folder.

    Returns:
        (str) Full path to the current Google Drive folder
    """
    gdrive_db_path = "Library/Application Support/Google/Drive/sync_config.db"
    yosemite_gdrive_db_path = (
        "Library/Application Support/Google/Drive/user_default/sync_config.db"
    )
    yosemite_gdrive_db = os.path.join(os.environ["HOME"], yosemite_gdrive_db_path)
    if os.path.isfile(yosemite_gdrive_db):
        gdrive_db_path = yosemite_gdrive_db

    googledrive_home: str | None = None

    gdrive_db = (
        gdrive_db_path
        if os.path.isabs(gdrive_db_path)
        else os.path.join(os.environ["HOME"], gdrive_db_path)
    )
    if os.path.isfile(gdrive_db):
        try:
            with sqlite3.connect(gdrive_db) as con:
                cur = con.cursor()
                query = (
                    "SELECT data_value "
                    "FROM data "
                    "WHERE entry_key = 'local_sync_root_path';"
                )
                cur.execute(query)
                data = cur.fetchone()
                if data and data[0]:
                    googledrive_home = str(data[0])
        except sqlite3.Error:
            googledrive_home = None

    if googledrive_home:
        return googledrive_home

    error(
        constants.ERROR_UNABLE_TO_FIND_STORAGE.format(
            provider="Google Drive install",
        ),
    )


def get_icloud_folder_location() -> str:
    """
    Try to locate the iCloud Drive folder.

    Returns:
        (str) Full path to the iCloud Drive folder.
    """
    yosemite_icloud_path = "~/Library/Mobile Documents/com~apple~CloudDocs/"

    icloud_home = os.path.expanduser(yosemite_icloud_path)

    if not os.path.isdir(icloud_home):
        error(constants.ERROR_UNABLE_TO_FIND_STORAGE.format(provider="iCloud Drive"))

    return str(icloud_home)


def is_process_running(process_name: str) -> bool:
    """
    Check if a process with the given name is running.

    Args:
        (str): Process name, e.g. "Sublime Text"

    Returns:
        (bool): True if the process is running
    """
    is_running: bool = False

    # On systems with pgrep, check if the given process is running
    if os.path.isfile("/usr/bin/pgrep"):
        with open(os.devnull, "wb") as dev_null:
            returncode: int = subprocess.call(
                ["/usr/bin/pgrep", process_name], stdout=dev_null,
            )
            is_running = bool(returncode == 0)

    return is_running


def delete_named_pipes(path: str) -> None:
    """
    Delete the named pipes located on the given path, recursively, on macOS.

    Links are not followed.

    Args:
        path (str): Path to the file or folder to delete the named pipes from.
    """
    if platform.system() == constants.PLATFORM_DARWIN:
        # An ACL on a named pipe can prevent its deletion. Without -R, chmod
        # doesn't open the named pipe, so it doesn't wait
        remove_acls = ["-exec", "/bin/chmod", "-N", "{}", ";"]
        if os.path.isdir(path):
            # An ACL on the folder of the named pipe (.) can prevent it too
            remove_acls = ["-execdir", "/bin/chmod", "-N", ".", "{}", ";"]
        subprocess.call(["/usr/bin/find", path, "-type", "p", *remove_acls, "-delete"])


def remove_acl(path: str) -> None:
    """
    Remove the ACL of the file or folder located on the given path.

    Also remove the ACL of any file and folder below the given one,
    recursively.

    Args:
        path (str): Path to the file or folder to remove the ACL for,
                    recursively.
    """
    # Some files have ACLs, let's remove them recursively
    if platform.system() == constants.PLATFORM_DARWIN and os.path.isfile("/bin/chmod"):
        subprocess.call(["/bin/chmod", "-R", "-N", path])
    elif (platform.system() == constants.PLATFORM_LINUX) and os.path.isfile(
        "/bin/setfacl",
    ):
        subprocess.call(["/bin/setfacl", "-R", "-b", path])


def remove_immutable_attribute(path: str) -> None:
    """
    Remove the immutable attribute of the given path.

    Remove the immutable attribute of the file or folder located on the given
    path. Also remove the immutable attribute of any file and folder below the
    given one, recursively.

    Args:
        path (str): Path to the file or folder to remove the immutable
                    attribute for, recursively.
    """
    # Some files have ACLs, let's remove them recursively
    if (platform.system() == constants.PLATFORM_DARWIN) and os.path.isfile(
        "/usr/bin/chflags",
    ):
        subprocess.call(["/usr/bin/chflags", "-R", "nouchg", path])
    elif platform.system() == constants.PLATFORM_LINUX and os.path.isfile(
        "/usr/bin/chattr",
    ):
        subprocess.call(["/usr/bin/chattr", "-R", "-f", "-i", path])


def can_file_be_synced_on_current_platform(path: str) -> bool:
    """
    Check if the given path can be synced locally.

    Check if it makes sense to sync the file at the given path on the current
    platform.
    For now we don't sync any file in the ~/Library folder on GNU/Linux.
    There might be other exceptions in the future.

    Args:
        (str): Path to the file or folder to check. If relative, prepend it
               with the home folder.
               'abc' becomes '~/abc'
               '/def' stays '/def'

    Returns:
        (bool): True if given file can be synced
    """
    can_be_synced: bool = True

    # If the given path is relative, prepend home
    fullpath: str = os.path.join(os.environ["HOME"], path)

    # Compute the ~/Library path on macOS
    # End it with a slash because we are looking for this specific folder and
    # not any file/folder named LibrarySomething
    library_path: str = os.path.join(os.environ["HOME"], "Library/")

    is_linux = platform.system() == constants.PLATFORM_LINUX
    if is_linux and fullpath.startswith(library_path):
        can_be_synced = False

    return can_be_synced
