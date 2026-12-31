from configparser import ConfigParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_config(path):
    c = ConfigParser(interpolation=None)
    if not c.read(path):
        raise ValueError("Cannot read configuration: " + str(path))
    values = {
        "host": c.get("cups", "host"),
        "port": c.getint("cups", "port"),
        "poll": c.getfloat("cups", "poll_seconds"),
        "timeout": c.getfloat("cups", "timeout_seconds"),
        "printer": c.get("cups", "printer").strip(),
        "show_job_details": c.getboolean("cups", "show_job_details"),
        "driver_path": str(Path(c.get("display", "driver_path")).expanduser()),
        "rotation": c.getint("display", "rotation"),
        "touch_poll": c.getfloat("display", "touch_poll_seconds"),
        "min_auto": c.getfloat("display", "min_auto_refresh_seconds"),
        "full_after": c.getint("display", "full_after_partials"),
        "sleep_after": c.getfloat("display", "sleep_after_seconds"),
    }
    if not values["host"] or not 1 <= values["port"] <= 65535:
        raise ValueError("Invalid CUPS endpoint")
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
    return values
