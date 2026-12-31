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

from settings import ROOT, load_config, ConfigStore, defaults_for, TABS

LOG = logging.getLogger("cups-monitor")


def empty_snapshot(error=None):
    return dict(connected=False, printers=[], jobs=[], queue_error=None,
                timestamp=None, error=error, last_good=None)


def query(cfg):
    # Isolate libcups calls so a down server cannot freeze the touchscreen.
    # This also guarantees a timeout on DNS/TCP/IPP operations.
    args = [sys.executable, str(ROOT / "cups_query.py"), cfg["host"],
            str(cfg["port"]), cfg["printer"], "1" if cfg["show_job_details"] else "0", cfg["connection"]]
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
        self.cfg, self.stop = dict(cfg), stop
        self.epoch = 0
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

    def reconfigure(self, cfg):
        with self.lock:
            self.cfg = dict(cfg)
            self.epoch += 1
            self.snapshot = empty_snapshot()
            self.generation += 1
        self.trigger()

    def run(self):
        last_good = None
        last_problem = None
        last_epoch = -1
        while not self.stop.is_set():
            began = time.monotonic()
            with self.lock:
                self.wake.clear()
                epoch, cfg = self.epoch, dict(self.cfg)
            if epoch != last_epoch:
                last_good, last_problem = None, None
                last_epoch = epoch
            result = query(cfg)
            with self.lock:
                if epoch != self.epoch:
                    continue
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
                if epoch != self.epoch:
                    continue
                self.snapshot = result
                self.generation += 1
            delay = max(0.5, cfg["poll"] - (time.monotonic() - began))
            self.wake.wait(delay)


def get_system(cfg):
    stats = dict(host=socket.gethostname(), ip="?", temp="?", ram="?", uptime="?")
    try:
        route = subprocess.check_output(["ip", "route", "get", "1.1.1.1" if cfg.get("connection") == "local" else cfg["host"]],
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
    for page in ("cups", "display", "maintenance", "diagnostics", "touch", "about"):
        view.setup.open(page, cfg)
        view.diagnostics = {"cups":"active", "monitor":"active", "query":"OK", "cpu_ram":"12% / 95 MiB",
                            "disk":"4.2/8.0 GiB", "wifi_ip":"-55 dBm / 192.0.2.20",
                            "driver":"TP_lib V4 / GT1151", "connection":"TCP + TLS"}
        im = view.render(sample("idle"), SYSTEM, cfg)
        name = "setup-"+page
        im.save(dest/(name+".png"))
        cards.append((name, im))
    view.setup.open("cups", cfg)
    view.setup.index = 1
    view.setup.tap(120, 55, sample("idle"), cfg)
    im = view.render(sample("idle"), SYSTEM, cfg)
    im.save(dest/"setup-keyboard.png")
    cards.append(("setup-keyboard", im))
    calibration_image().save(dest/"touch-test.png")
    sheet = Image.new("RGB", (1060, ((len(cards)+1)//2)*285+10), "white")
    d = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(cards):
        x, y = 15+(i%2)*525, 10+(i//2)*285
        d.text((x, y), name.upper(), fill="black")
        enlarged = im.convert("RGB").resize((500,244), Image.Resampling.NEAREST if hasattr(Image, "Resampling") else Image.NEAREST)
        sheet.paste(enlarged, (x,y+20))
        d.rectangle((x-1,y+19,x+500,y+264), outline="black")
    sheet.save(dest/"overview.png")
    LOG.info("Sample previews saved to %s (not live data)", dest)


def run(cfg, args, stop, store=None):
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
            view.tab = TABS.index(cfg.get("default_screen", "HOME"))
            worker = Poller(cfg, stop)
            worker.start()
            s = empty_snapshot()
            generation = 0
            last = None
            last_rendered_at = 0
            sysinfo = {}
            previous_connected = None
            pending = False
            last_error = None
            previous_payload = None
            restarting = False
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
                force_full = False
                # Ignore timestamps, not just identical rendered pixels. This
                # avoids needless Pillow work on an idle ARMv6 Pi.
                payload = {k: v for k, v in s.items() if k not in ("timestamp", "last_good")}
                visible_change = payload != previous_payload
                previous_payload = payload
                check_status_changed = False
                problem = s.get("error") or s.get("queue_error")
                if problem:
                    last_error = problem
                if view.setup.test_generation is not None and generation > view.setup.test_generation:
                    view.setup.test_status = ("CUPS OK" if s["connected"] and not s["queue_error"] else "Check failed")
                    view.setup.test_generation = None
                    check_status_changed = True
                event = hat.tap()
                if event and last is not None:
                    _, _, (x,y) = event
                    action = view.tap(x, y, s, cfg)
                    if action == "navigate":
                        nav = True
                    elif action == "refresh":
                        # Query immediately, but never force an identical frame.
                        view.setup.message = ""
                        view.setup.test_generation = generation
                        view.setup.test_status = "Checking..."
                        worker.trigger()
                        nav = True
                    elif action == "full":
                        force_full = True
                        nav = True
                    elif action in ("save", "defaults"):
                        nav = True
                        try:
                            if store is None:
                                raise ValueError("No writable config")
                            candidate = (defaults_for(cfg) if action == "defaults" else dict(view.setup.draft))
                            old = dict(cfg)
                            store.save(candidate)
                            cfg.update(candidate)
                            if any(old[k] != cfg[k] for k in ("host","port","connection","printer","show_job_details","poll","timeout")):
                                worker.reconfigure(cfg)
                                generation, s = worker.read()
                                view.printer_name = None
                                view.queue_page = 0
                                last_error = None
                                view.setup.test_generation = None
                                view.setup.test_status = ""
                                sysinfo = {}
                            force_full = old["rotation"] != cfg["rotation"]
                            if action == "save":
                                view.setup.saved(cfg)
                            else:
                                view.setup.message = "Preferences reset"
                        except (OSError, ValueError) as exc:
                            LOG.warning("Cannot save configuration: %s", exc)
                            view.setup.message = "SAVE FAILED"
                    elif action == "diagnostics":
                        from diagnostics import collect
                        view.diagnostics = collect(cfg, s, get_system(cfg), last_error)
                        nav = True
                    elif action == "restart":
                        from PIL import Image, ImageDraw
                        from ui import label
                        notice = Image.new("1", (250, 122), 255)
                        label(ImageDraw.Draw(notice), 0, 50, "Restarting monitor...", 14, True, 250, "center")
                        hat.show(notice)
                        restarting = True
                        return True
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
                if last is None or nav or visible_change or check_status_changed or system_changed or force_full or (pending and due):
                    image = view.render(s, sysinfo, cfg)
                    data = image.tobytes()
                    pending = data != last
                    if force_full or (pending and (last is None or nav or due or (generation == 1 and changed))):
                        if force_full:
                            hat.show(image, force_full=True)
                        else:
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
            if worker and locals().get("restarting"):
                # Let the bounded read-only query finish before replacing the process.
                worker.thread.join(122)
                if worker.thread.is_alive():
                    raise RuntimeError("Monitor restart blocked by unfinished CUPS query")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version",
                        version="CUPS Monitor " + (ROOT/"VERSION").read_text().strip())
    parser.add_argument("--config", type=Path, default=None,
                        help="Config file (default: config.ini; previews use config.example.ini)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="Query CUPS and print JSON; no GPIO")
    group.add_argument("--once", action="store_true", help="Show one live frame, then exit")
    group.add_argument("--touch-test", action="store_true", help="Display touch calibration targets")
    group.add_argument("--preview", type=Path, metavar="DIR", help="Render mock screenshots; no GPIO or CUPS")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = args.config if args.config is not None else ROOT/"config.ini"
        if args.preview and args.config is None:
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
        store = ConfigStore(config)
        if run(cfg, args, stop, store):
            os.execv(sys.executable, [sys.executable, *sys.argv])
        return 0
    except Exception as exc:
        LOG.exception("Monitor stopped: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
