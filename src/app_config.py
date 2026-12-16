# Manages local MySQL connection settings and stored credentials

import json
import os
from pathlib import Path

import keyring


APP_NAME = "PostFireHazardScreening"
CONFIG_DIR = Path(os.environ["APPDATA"]) / APP_NAME
CONFIG_FILE = CONFIG_DIR / "database.json"

KEYRING_SERVICE = "PostFireHazardScreening-MySQL"

# Save database settings and store the password securely
def save_database_settings(settings, password):
    
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)

    settings = {
        "host": settings["host"],
        "port": int(settings.get("port", 3306)),
        "user": settings["user"],
        "database": settings["database"],
    }

    # Store the password in Windows Credential Manager
    keyring.set_password(
        KEYRING_SERVICE,
        settings["user"],
        password
    )

    # Save connection settings without the password
    CONFIG_FILE.write_text(
        json.dumps(settings, indent=4),
        encoding="utf-8"
    )

# Load saved MySQL connection settings
def load_database_settings():
    
    if not CONFIG_FILE.is_file():
        raise FileNotFoundError(
            "Database connection has not been configured."
        )

    return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))

# Retrieve the MySQL password from Windows Credential Manager
def load_database_password(settings):
    
    password = keyring.get_password(
        KEYRING_SERVICE,
        settings["user"]
    )

    if password is None:
        raise RuntimeError(
            "Database password not found. Configure the connection again."
        )

    return password
