"""Local MySQL configuration for the app."""

import json
import os
from pathlib import Path

import keyring


APP_NAME = "PostFireHazardScreening"
CONFIG_DIR = Path(os.environ["APPDATA"]) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "database.json"

KEYRING_SERVICE = "PostFireHazardScreening-MySQL"


def save_database_settings(settings, password):
    """Save database settings and store the password securely."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    settings = {
        "host": settings["host"],
        "port": int(settings.get("port", 3306)),
        "user": settings["user"],
        "database": settings["database"],
    }

    # Store the password in Windows Credential Manager.
    keyring.set_password(
        KEYRING_SERVICE,
        settings["user"],
        password
    )

    # Save non password connection settings locally.
    CONFIG_FILE.write_text(
        json.dumps(settings, indent=4),
        encoding="utf-8"
    )


def load_database_settings():
    """Load saved MySQL connection settings."""
    if not CONFIG_FILE.is_file():
        raise FileNotFoundError(
            "Database connection has not been configured."
        )

    return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))


def load_database_password(settings):
    """Retrieve the MySQL password from Windows Credential Manager."""
    password = keyring.get_password(
        KEYRING_SERVICE,
        settings["user"]
    )

    if password is None:
        raise RuntimeError(
            "Database password not found. Configure the connection again."
        )

    return password
