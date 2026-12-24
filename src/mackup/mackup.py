"""
The Mackup Class.

The Mackup class is keeping all the state that Mackup needs to keep during its
runtime. It also provides easy to use interface that is used by the Mackup UI.
The only UI for now is the command line.
"""

import os
import os.path

from . import appsdb, config, utils


class Mackup:
    """Main Mackup class."""

    def __init__(self, config_file: str | None = None) -> None:
        """Mackup Constructor."""
        self._config: config.Config = config.Config(config_file)

        self.mackup_folder: str = self._config.fullpath

    def check_for_usable_environment(self) -> None:
        """Check if the current env is usable and has everything's required."""

        # Allow only explicit superuser usage
        if os.geteuid() == 0 and not utils.CAN_RUN_AS_ROOT:
            utils.error(
                "Running Mackup as superuser can be dangerous."
                " Don't do it unless you know what you're doing!"
                " Run mackup --help for guidance.",
            )

        # Do we have a folder set to save Mackup content into?
        if not os.path.isdir(self._config.path):
            utils.error(
                f"Unable to find the storage folder: {self._config.path}",
            )

        # Is Sublime Text running?
        # if is_process_running('Sublime Text'):
        #    error("Sublime Text is running. It is known to cause problems"
        #          " when Sublime Text is running while I backup or restore"
        #          " its configuration files. Please close Sublime Text and"
        #          " run me again.")

    def check_for_usable_backup_env(self, *, dry_run: bool = False) -> None:
        """Check if the current env can be used to back up files."""
        self.check_for_usable_environment()
        if not dry_run:
            self.create_mackup_home()

    def check_for_usable_restore_env(self) -> None:
        """Check if the current env can be used to restore files."""
        self.check_for_usable_environment()

        if not os.path.isdir(self.mackup_folder):
            utils.error(
                f"Unable to find the Mackup folder: {self.mackup_folder}\n"
                "You might want to back up some files or get your"
                " storage directory synced first.",
            )

    def create_mackup_home(self) -> None:
        """If the Mackup home folder does not exist, create it."""
        if not os.path.isdir(self.mackup_folder):
            if utils.confirm(
                "Mackup needs a directory to store your"
                " configuration files\n"
                f"Do you want to create it now? <{self.mackup_folder}>",
            ):
                os.makedirs(self.mackup_folder)
            else:
                utils.error("Mackup can't do anything without a home =(")

    def get_apps_to_backup(self, app_db: appsdb.ApplicationsDatabase) -> set[str]:
        """
        Get the list of applications that should be backed up by Mackup.

        It's the list of allowed apps minus the list of ignored apps.

        Args:
            app_db (ApplicationsDatabase): The supported applications

        Returns:
            (set) List of application names to back up
        """
        supported_apps: set[str] = app_db.get_app_names()
        apps_to_sync: set[str] = self._config.apps_to_sync
        apps_to_ignore: set[str] = self._config.apps_to_ignore

        # An app name listed in the config file that Mackup does not support
        # is most likely a typo or an old name. Stop here with a clear error
        # instead of crashing later with a raw KeyError when the app is looked
        # up, or syncing an app the user wanted to ignore.
        unknown_apps = sorted((apps_to_sync | apps_to_ignore) - supported_apps)
        if unknown_apps:
            plural = "s" if len(unknown_apps) > 1 else ""
            utils.error(
                f"Unsupported application{plural} in your configuration file: "
                f"{', '.join(unknown_apps)}\n"
                "Run `mackup list` to see the supported names. If your Mackup"
                " folder has a copy of your configuration file, fix it there"
                " too, or the next restore will bring the old one back.",
            )

        # If a list of apps to sync is specified, we only allow those
        # Or we allow every supported app by default
        return (apps_to_sync or supported_apps) - apps_to_ignore
