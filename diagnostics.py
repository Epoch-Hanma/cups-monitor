"""On-demand local diagnostics; never administer CUPS or system services."""
import shutil
import subprocess
from pathlib import Path
import time


def service_state(name):
    try:
        p = subprocess.run(["systemctl", "is-active", name], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, timeout=2)
        return p.stdout.strip() or "Unknown"
    except (OSError, subprocess.SubprocessError):
        return "Unavailable"


def cpu_sample():
    def read():
        return [int(x) for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    try:
        a = read()
        time.sleep(0.1)
        b = read()
        total = sum(b)-sum(a)
        idle = b[3]+b[4]-a[3]-a[4]
        return str(round(100*(total-idle)/total))+"%" if total > 0 else "?"
    except (OSError, ValueError, IndexError):
        return "?"


def wifi():
    try:
        rows = Path("/proc/net/wireless").read_text().splitlines()[2:]
        return str(round(float(rows[0].split()[3])))+" dBm" if rows else "No Wi-Fi"
    except (OSError, ValueError, IndexError):
        return "Unknown"


def collect(cfg, snapshot, system, last_error):
    try:
        d = shutil.disk_usage("/")
        disk = "{:.1f}/{:.1f} GiB".format(d.free/2**30, d.total/2**30)
    except OSError:
        disk = "Unknown"
    return {
        "cups": service_state("cups.service"),
        "monitor": service_state("cups-monitor.service"),
        "query": ("OK" if snapshot["connected"] and not snapshot["queue_error"]
                  else "Partial" if snapshot["connected"] else "Unavailable"),
        "cpu_ram": cpu_sample()+" / "+system.get("ram","?"),
        "disk": disk, "wifi_ip": wifi()+" / "+system.get("ip","?"),
        "error": last_error or "None", "driver": "TP_lib V4 / GT1151",
        "connection": "Local socket" if cfg["connection"] == "local" else "TCP + TLS",
    }
