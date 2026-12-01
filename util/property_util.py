"""PropertyUtil - reads connection settings from config.ini and builds an ODBC connection string."""

from __future__ import annotations

import configparser
import os
from pathlib import Path

from exception import DataAccessError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "config.ini"
CONFIG_ENV_VAR = "WORKHUB_CONFIG"     # optional override, e.g. a test-database config
SECTION = "database"


class PropertyUtil:
    """Utility class with a static method that returns the connection string."""

    @staticmethod
    def _config_path(file_path: str | os.PathLike[str] | None) -> Path:
        return Path(file_path or os.environ.get(CONFIG_ENV_VAR) or DEFAULT_CONFIG_FILE)

    @staticmethod
    def read_properties(file_path: str | os.PathLike[str] | None = None) -> dict[str, str]:
        """Return the [database] section of the settings file as a dict."""
        path = PropertyUtil._config_path(file_path)
        if not path.is_file():
            raise DataAccessError(f"Settings file not found: {path}")
        parser = configparser.ConfigParser()
        try:
            parser.read(path, encoding="utf-8")
        except configparser.Error as exc:
            raise DataAccessError(f"Settings file {path} is not valid: {exc}") from exc
        if not parser.has_section(SECTION):
            raise DataAccessError(f"Settings file {path} has no [{SECTION}] section.")
        return {key: value.strip() for key, value in parser.items(SECTION)}

    @staticmethod
    def _detect_driver() -> str:
        try:
            import pyodbc
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise DataAccessError("pyodbc is not installed. Run: pip install -r requirements.txt") from exc
        drivers = sorted(d for d in pyodbc.drivers() if "SQL Server" in d)
        odbc = [d for d in drivers if d.startswith("ODBC Driver")]
        if odbc:
            return max(odbc, key=lambda d: int("".join(ch for ch in d if ch.isdigit()) or 0))
        if drivers:
            return drivers[-1]
        raise DataAccessError("No SQL Server ODBC driver found. Install 'ODBC Driver 18 for SQL Server'.")

    @staticmethod
    def get_property_string(file_path: str | os.PathLike[str] | None = None) -> str:
        """Read hostname, database, username, password and port and return a connection string."""
        props = PropertyUtil.read_properties(file_path)

        hostname = props.get("hostname") or "localhost"
        database = props.get("database")
        if not database:
            raise DataAccessError("The settings file must define 'database'.")

        server = hostname
        if props.get("instance"):
            server = f"{hostname}\\{props['instance']}"
        if props.get("port"):
            server = f"{server},{props['port']}"

        parts = {
            "DRIVER": "{" + (props.get("driver") or PropertyUtil._detect_driver()) + "}",
            "SERVER": server,
            "DATABASE": database,
        }
        if props.get("trusted_connection", "no").lower() in ("yes", "true", "1"):
            parts["Trusted_Connection"] = "yes"
        else:
            if not props.get("username"):
                raise DataAccessError("SQL authentication needs 'username' (and 'password') in the settings file.")
            parts["UID"] = props["username"]
            parts["PWD"] = "{" + props.get("password", "").replace("}", "}}") + "}"
        if props.get("encrypt"):
            parts["Encrypt"] = props["encrypt"]
        if props.get("trust_server_certificate"):
            parts["TrustServerCertificate"] = props["trust_server_certificate"]
        if props.get("connection_timeout"):
            parts["Connection Timeout"] = props["connection_timeout"]
        return ";".join(f"{key}={value}" for key, value in parts.items()) + ";"
