"""Validated settings and atomic, private runtime configuration writes."""
from configparser import ConfigParser
from pathlib import Path
import os
import re
import tempfile
from ipaddress import ip_address

ROOT = Path(__file__).resolve().parent
SOCKET = "/run/cups/cups.sock"
VERSION = (ROOT / "VERSION").read_text().strip()
TABS = ("HOME", "QUEUE", "PRINTER", "SYSTEM", "SETUP")
FIELDS = {
    "host": ("cups", "host", str), "port": ("cups", "port", int),
    "poll": ("cups", "poll_seconds", float), "timeout": ("cups", "timeout_seconds", float),
    "printer": ("cups", "printer", str), "show_job_details": ("cups", "show_job_details", bool),
    "connection": ("cups", "connection", str),
    "driver_path": ("display", "driver_path", str), "rotation": ("display", "rotation", int),
    "touch_poll": ("display", "touch_poll_seconds", float),
    "min_auto": ("display", "min_auto_refresh_seconds", float),
    "full_after": ("display", "full_after_partials", int),
    "sleep_after": ("display", "sleep_after_seconds", float),
    "invert": ("display", "invert", bool), "default_screen": ("display", "default_screen", str),
}
NEW_DEFAULTS = {"connection": "tls", "invert": False, "default_screen": "HOME"}


def valid_host(host):
    if not host or len(host) > 253:
        return False
    try:
        ip_address(host)
        return "%" not in host
    except ValueError:
        return all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
                   for part in host.rstrip(".").split("."))


def validate(values):
    if not valid_host(values["host"]) or not 1 <= values["port"] <= 65535:
        raise ValueError("Invalid CUPS host or port")
    if values["connection"] not in ("tls", "local"):
        raise ValueError("Connection must be tls or local")
    if not (2 <= values["poll"] <= 3600 and 3 <= values["timeout"] <= 120):
        raise ValueError("Invalid CUPS poll/timeout")
    if values["rotation"] not in (90, 270):
        raise ValueError("Rotation must be 90 or 270")
    if not 0.02 <= values["touch_poll"] <= 0.25:
        raise ValueError("Touch polling must be 0.02–0.25 seconds")
    if not 0 <= values["min_auto"] <= 3600:
        raise ValueError("Automatic refresh minimum must be 0–3600 seconds")
    if not 1 <= values["full_after"] <= 50 or not 5 <= values["sleep_after"] <= 3600:
        raise ValueError("Invalid panel refresh/sleep setting")
    if values["default_screen"] not in TABS:
        raise ValueError("Invalid default screen")
    if any(ch in values["printer"] for ch in "\r\n\x00"):
        raise ValueError("Invalid printer name")
    return values


def load_config(path):
    c = ConfigParser(interpolation=None)
    if not c.read(path):
        raise ValueError("Cannot read configuration: " + str(path))
    values = {}
    for key, (section, option, kind) in FIELDS.items():
        method = {str: c.get, int: c.getint, float: c.getfloat, bool: c.getboolean}[kind]
        kw = {"fallback": NEW_DEFAULTS[key]} if key in NEW_DEFAULTS else {}
        values[key] = method(section, option, **kw)
    values["driver_path"] = str(Path(values["driver_path"]).expanduser())
    values["printer"] = values["printer"].strip()
    values["host"] = values["host"].strip()
    return validate(values)


class ConfigStore:
    """Only overwrite the file we loaded, preserving unknown INI options."""
    def __init__(self, path):
        self.path = Path(path)
        self.original = self.path.read_bytes()

    def save(self, values):
        validate(values)
        if self.path.read_bytes() != self.original:
            raise ValueError("Config changed on disk; restart first")
        c = ConfigParser(interpolation=None)
        c.read_string(self.original.decode("utf-8"))
        for key, (section, option, kind) in FIELDS.items():
            if not c.has_section(section):
                c.add_section(section)
            value = values[key]
            if kind is bool:
                value = "yes" if value else "no"
            elif kind is float:
                value = format(value, "g")
            c.set(section, option, str(value))
        fd, filename = tempfile.mkstemp(prefix=".config-", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                c.write(f)
                f.flush()
                os.fsync(f.fileno())
            # mkstemp creates 0600; don't broaden access to private settings.
            new_bytes = Path(filename).read_bytes()
            if self.path.read_bytes() != self.original:
                raise ValueError("Config changed on disk; restart first")
            os.replace(filename, self.path)
            self.original = new_bytes
        finally:
            if os.path.exists(filename):
                os.unlink(filename)


def defaults_for(cfg):
    """Reset monitor preferences, retaining the working endpoint and driver path."""
    values = load_config(ROOT / "config.example.ini")
    for key in ("driver_path", "host", "port", "connection", "printer"):
        values[key] = cfg[key]
    return values
