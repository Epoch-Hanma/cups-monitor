#!/usr/bin/env python3
"""Read-only CUPS monitor for Raspberry Pi Zero W + Waveshare Touch V4."""
import argparse
import fcntl
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from settings import ROOT, load_config

LOG = logging.getLogger("cups-monitor")


def empty_snapshot(error=None):
    return dict(connected=False, printers=[], jobs=[], queue_error=None,
                timestamp=None, error=error, last_good=None)


def query(cfg):
    # Isolate libcups calls so a down server cannot freeze the touchscreen.
    # This also guarantees a timeout on DNS/TCP/IPP operations.
    args = [sys.executable, str(ROOT / "cups_query.py"), cfg["host"],
            str(cfg["port"]), cfg["printer"], "1" if cfg["show_job_details"] else "0"]
    try:
        proc = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, text=True, timeout=cfg["timeout"])
        if proc.returncode != 0:
            return empty_snapshot("CUPS query exited " + str(proc.returncode))
        result = json.loads(proc.stdout)
        if not isinstance(result, dict) or "connected" not in result:
            raise ValueError("Malformed CUPS response")
        return result
    except subprocess.TimeoutExpired:
        return empty_snapshot("CUPS request timed out")
    except (ValueError, OSError) as exc:
        return empty_snapshot("CUPS query failed: " + str(exc)[:150])


class Poller:
    def __init__(self, cfg, stop):
        self.cfg, self.stop = cfg, stop
        self.wake = threading.Event()
        self.lock = threading.Lock()
        self.snapshot = empty_snapshot()
        self.generation = 0
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()

    def read(self):
        with self.lock:
            return self.generation, self.snapshot

    def trigger(self):
        self.wake.set()

    def run(self):
        last_good = None
        last_problem = None
        while not self.stop.is_set():
            began = time.monotonic()
            result = query(self.cfg)
            if result["connected"]:
                last_good = result["timestamp"]
            result["last_good"] = last_good
            problem = result.get("error") or result.get("queue_error")
            if problem != last_problem:
                if problem:
                    LOG.warning("CUPS: %s", problem)
                else:
                    LOG.info("CUPS recovered")
            elif self.generation == 0 and not problem:
                LOG.info("Connected to CUPS")
            last_problem = problem
            with self.lock:
                self.snapshot = result
                self.generation += 1
            delay = max(0.5, self.cfg["poll"] - (time.monotonic() - began))
            self.wake.wait(delay)
            self.wake.clear()


def get_system(cfg):
    stats = dict(host=socket.gethostname(), ip="?", temp="?", ram="?", uptime="?")
    try:
        route = subprocess.check_output(["ip", "route", "get", cfg["host"]],
                                        stderr=subprocess.DEVNULL, text=True,
                                        timeout=1).split()
        if "src" in route:
            stats["ip"] = route[route.index("src")+1]
    except (OSError, subprocess.SubprocessError, IndexError):
        pass
    try:
        value = int(Path("/sys/class/thermal/thermal_zone0/temp").read_text())
        stats["temp"] = str(round(value/1000)) + " C"
    except (OSError, ValueError):
        pass
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, value = line.split(":", 1)
            values[k] = int(value.split()[0])
        total = values["MemTotal"]
        free = values.get("MemAvailable", values.get("MemFree", 0))
        stats["ram"] = str((total-free)//1024) + "/" + str(total//1024) + " MiB"
    except (OSError, ValueError, KeyError):
        pass
    try:
        up = int(float(Path("/proc/uptime").read_text().split()[0]))
        days, seconds = divmod(up, 86400)
        hours, seconds = divmod(seconds, 3600)
        stats["uptime"] = str(days)+"d "+str(hours)+"h "+str(seconds//60)+"m"
    except (OSError, ValueError, IndexError):
        pass
    return stats


def preview(cfg, dest):
    from PIL import Image, ImageDraw
    from sample_data import sample, SYSTEM
    from ui import View, calibration_image
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    view = View()
    cards = []
    for name, tab, scenario in [
        ("home-idle", 0, "idle"), ("home-printing", 0, "printing"),
        ("home-error", 0, "error"), ("home-offline", 0, "offline"),
        ("queue", 1, "printing"), ("printer", 2, "printing"),
        ("system", 3, "idle"), ("setup", 4, "idle")]:
        view.tab = tab
        im = view.render(sample(scenario), SYSTEM, cfg)
        im.save(dest / (name + ".png"))
        cards.append((name, im))
    calibration_image().save(dest/"touch-test.png")
    sheet = Image.new("RGB", (1060, 1150), "white")
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(cards):
        x, y = 15+(i%2)*525, 10+(i//2)*285
        d.text((x, y), name.upper(), fill="black")
        enlarged = im.convert("RGB").resize((500,244), Image.Resampling.NEAREST if hasattr(Image, "Resampling") else Image.NEAREST)
        sheet.paste(enlarged, (x,y+20))
        d.rectangle((x-1,y+19,x+500,y+264), outline="black")
    sheet.save(dest/"overview.png")
    LOG.info("Sample previews saved to %s (not live data)", dest)


def run(cfg, args, stop):
    from hardware import Hat
    from ui import View, calibration_image
    # Prevent concurrent access by the service and a manual invocation.
    with open(ROOT / ".hardware.lock", "a") as lockfile:
        try:
            fcntl.flock(lockfile, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Monitor already running. Stop the service before testing.")
        hat = Hat(cfg)
        worker = None
        try:
            if args.touch_test:
                hat.show(calibration_image(), force_full=True)
                print("Tap TL, TR, BL, BR. Check the reported corner; Ctrl+C exits.", flush=True)
                while not stop.is_set():
                    event = hat.tap()
                    if event:
                        rx, ry, (x, y) = event
                        corner = ("T" if y < 61 else "B") + ("L" if x < 125 else "R")
                        print("raw=({}, {})  screen=({}, {})  corner={}".format(
                            rx, ry, x, y, corner), flush=True)
                    hat.sleep_if_idle()
                    stop.wait(cfg["touch_poll"])
                return
            view = View()
            worker = Poller(cfg, stop)
            worker.start()
            s = empty_snapshot()
            generation = 0
            last = None
            last_rendered_at = 0
            sysinfo = {}
            previous_connected = None
            pending = False
            # --once waits for first result and renders one live frame.
            if args.once:
                while not stop.is_set() and worker.read()[0] == 0:
                    stop.wait(0.1)
                if not stop.is_set():
                    _, s = worker.read()
                    hat.show(view.render(s, sysinfo, cfg), force_full=True)
                    print("Rendered one live dashboard. CUPS connected:", s["connected"])
                return
            while not stop.is_set():
                now = time.monotonic()
                new_gen, s = worker.read()
                changed = new_gen != generation
                generation = new_gen
                nav = False
                event = hat.tap()
                if event and last is not None:
                    _, _, (x,y) = event
                    action = view.tap(x, y, s)
                    if action == "navigate":
                        nav = True
                    elif action == "refresh":
                        # Query immediately, but never force an identical frame.
                        worker.trigger()
                # System information is a snapshot: sample on opening/re-tapping
                # SYSTEM or on a real CUPS connection transition, not a timer.
                # Freeze Last OK with it so successful polls do not cause redraws.
                system_changed = False
                connection_changed = s["connected"] != previous_connected
                if view.tab == 3 and (nav or not sysinfo or connection_changed):
                    sysinfo = get_system(cfg)
                    sysinfo["last_ok"] = s.get("last_good") or s.get("timestamp")
                    system_changed = True
                previous_connected = s["connected"]
                due = now - last_rendered_at >= cfg["min_auto"]
                # CUPS polling and rendering are independent from panel refresh.
                # Even a new snapshot or a tap only sends changed visible pixels.
                # No clock, elapsed-time, or daily full-redraw trigger exists.
                if last is None or nav or changed or system_changed or (pending and due):
                    image = view.render(s, sysinfo, cfg)
                    data = image.tobytes()
                    pending = data != last
                    if pending and (last is None or nav or due or (generation == 1 and changed)):
                        hat.show(image)
                        last = data
                        pending = False
                        last_rendered_at = time.monotonic()
                hat.sleep_if_idle()
                stop.wait(cfg["touch_poll"])
        finally:
            stop.set()
            if worker:
                worker.trigger()
            hat.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version",
                        version="CUPS Monitor " + (ROOT/"VERSION").read_text().strip())
    parser.add_argument("--config", type=Path, default=None,
                        help="Config file (default: config.ini; previews can use the example)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Query CUPS and print JSON; no GPIO")
    group.add_argument("--once", action="store_true", help="Show one live frame, then exit")
    group.add_argument("--touch-test", action="store_true", help="Display touch calibration targets")
    group.add_argument("--preview", type=Path, metavar="DIR", help="Render mock screenshots; no GPIO or CUPS")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = args.config if args.config is not None else ROOT/"config.ini"
        if args.preview and args.config is None and not config.is_file():
            config = ROOT/"config.example.ini"
        if not config.is_file():
            raise ValueError("Missing config. Copy config.example.ini to config.ini and edit it.")
        cfg = load_config(config)
        if args.check:
            result = query(cfg)
            print(json.dumps(result, indent=2))
            return 0 if result["connected"] and not result["queue_error"] else 1
        if args.preview:
            preview(cfg, args.preview)
            return 0
        stop = threading.Event()
        def request_stop(*_):
            stop.set()
        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)
        run(cfg, args, stop)
        return 0
    except Exception as exc:
        LOG.exception("Monitor stopped: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
