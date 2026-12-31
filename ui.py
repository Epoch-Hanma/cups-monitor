"""250 x 122 monochrome UI. No hardware or CUPS imports."""
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from setup_ui import Setup

WIDTH, HEIGHT = 250, 122
TABS = ("HOME", "QUEUE", "PRINTER", "SYSTEM", "SETUP")
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
JOB_STATES = {3: "Pending", 4: "Held", 5: "Printing", 6: "Stopped",
              7: "Canceled", 8: "Aborted", 9: "Completed"}
FONTS = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(str(FONT_DIR / (
            "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)
    return FONTS[key]


def measure(draw, s, f):
    box = draw.textbbox((0, 0), s, font=f)
    return box[2] - box[0], box[3] - box[1], box


def fit(draw, value, f, width):
    s = " ".join(str(value).split())
    if measure(draw, s, f)[0] <= width:
        return s
    if width < measure(draw, "...", f)[0]:
        return ""
    while s and measure(draw, s + "...", f)[0] > width:
        s = s[:-1]
    return s.rstrip() + "..."


def label(d, x, y, value, size=12, bold=False, width=240, align="left", fill=0):
    f = font(size, bold)
    s = fit(d, value, f, width)
    w, _, b = measure(d, s, f)
    if align == "center":
        x += (width - w) // 2
    elif align == "right":
        x += width - w
    d.text((x - b[0], y - b[1]), s, font=f, fill=fill)


def button(d, x, y, w, h, title, active=False, size=10):
    d.rectangle((x, y, x+w-1, y+h-1), outline=0, fill=0 if active else 255)
    f = font(size, True)
    _, text_h, _ = measure(d, title, f)
    label(d, x+2, y+(h-text_h)//2, title, size, True,
          w-4, "center", 255 if active else 0)


def reason_text(p):
    if not p:
        return "Unknown"
    if p["reasons"]:
        return ", ".join(p["reasons"]).replace("-", " ")
    return "None reported"


def printer_status(p):
    if not p:
        return "NO PRINTER"
    if p["state"] == 5:
        return "STOPPED"
    reasons = [r.lower() for r in p["reasons"]]
    if any(r.endswith("-error") or r.startswith(("media-jam", "media-empty",
                "toner-empty", "offline", "door-open", "cover-open",
                "paused", "shutdown")) for r in reasons):
        return "ATTENTION"
    if p["accepting"] is False:
        return "NOT READY"
    if p["state"] == 4:
        return "PRINTING"
    if p["state"] == 3:
        return "IDLE"
    return "UNKNOWN"


def job_count(s):
    if not s["connected"] or s["queue_error"]:
        return "?"
    return str(len(s["jobs"]))


class View:
    def __init__(self):
        self.tab = 0
        self.printer_name = None
        self.queue_page = 0
        self.setup = Setup()
        self.diagnostics = {}

    def select(self, s):
        ps = s["printers"]
        if not ps:
            return None, 0
        for i, p in enumerate(ps):
            if p["name"] == self.printer_name:
                return p, i
        self.printer_name = ps[0]["name"]
        return ps[0], 0

    def tap(self, x, y, s, cfg=None):
        if y >= 99:
            target = min(4, x // 50)
            if self.tab == 4 and target != 4:
                if self.setup.confirm:
                    return None
                action = self.setup.leave(target)
                if not isinstance(action, tuple):
                    return action
            self.tab = target
            return "navigate"
        if self.tab == 1 and y >= 77:
            last = max(0, (len(s["jobs"])-1) // 2)
            if x < 64:
                self.queue_page = max(0, self.queue_page-1)
            elif x >= 186:
                self.queue_page = min(last, self.queue_page+1)
            return "navigate"
        if self.tab == 2 and y >= 77 and s["printers"]:
            _, i = self.select(s)
            if x < 64:
                i = (i-1) % len(s["printers"])
            elif x >= 186:
                i = (i+1) % len(s["printers"])
            self.printer_name = s["printers"][i]["name"]
            return "navigate"
        if self.tab == 4 and cfg is not None:
            action = self.setup.tap(x, y, s, cfg)
            if isinstance(action, tuple) and action[0] == "tab":
                self.tab = action[1]
                return "navigate"
            return action
        return None

    def render(self, s, sysinfo, cfg):
        image = Image.new("1", (WIDTH, HEIGHT), 255)
        d = ImageDraw.Draw(image)
        d.rectangle((0, 0, 249, 17), fill=0)
        titles = ("CUPS MONITOR", "PRINT QUEUE", "PRINTER DETAILS", "SYSTEM INFO", "SETUP")
        title = titles[self.tab]
        if self.tab == 4 and self.setup.page != "menu":
            title = {"cups":"CUPS SETTINGS", "display":"DISPLAY SETTINGS",
                     "maintenance":"MAINTENANCE", "about":"ABOUT", "keyboard":"EDIT "+self.setup.edit_key.upper(),
                     "touch":"TOUCH TEST", "diagnostics":"DIAGNOSTICS"}[self.setup.page]
        label(d, 5, 4, title, 11, True, 158, fill=255)
        state = "CUPS OK" if s["connected"] else ("CONNECTING" if s["error"] is None else "CUPS LOST")
        label(d, 160, 4, state, 10, True, 85, "right", 255)
        p, pi = self.select(s)
        if self.tab == 0:
            name = p["name"].replace("_", " ") if p else (
                "Waiting for CUPS" if s["error"] is None else "Server unavailable")
            if s["connected"] and not p:
                name = "No matching printer"
            label(d, 6, 22, name, 12, True, 237)
            d.line((165, 41, 165, 92), fill=0)
            status = printer_status(p) if s["connected"] else (
                "WAITING" if s["error"] is None else "CUPS LOST")
            size = 21 if len(status) <= 8 else 18
            label(d, 5, 44, status, size, True, 155)
            v = job_count(s)
            label(d, 170, 43, v, 25, True, 75, "center")
            label(d, 170, 73, "VISIBLE JOBS", 9, True, 75, "center")
            detail = "No issues reported" if p and not p["reasons"] else (
                reason_text(p) if p else "No matching queue" if s["connected"] else "Checking CUPS..." if s["error"] is None else "Retrying server")
            label(d, 6, 71, detail, 10, False, 154)
            if p and p["accepting"] is False:
                label(d, 6, 85, "Not accepting jobs", 10, True, 154)
            elif p and p["state"] == 3:
                label(d, 6, 85, "CUPS queue idle", 10, False, 154)
            elif s["connected"] and p:
                label(d, 6, 85, "CUPS reported state", 10, False, 154)
        elif self.tab == 1:
            jobs = s["jobs"]
            self.queue_page = min(self.queue_page, max(0, (len(jobs)-1)//2))
            if not s["connected"]:
                label(d, 5, 35, "CUPS unavailable", 15, True, 240, "center")
            elif s["queue_error"]:
                label(d, 5, 31, "Queue unavailable", 15, True, 240, "center")
                label(d, 5, 51, "Check CUPS permissions", 11, False, 240, "center")
            elif not jobs:
                label(d, 5, 33, "NO ACTIVE JOBS", 17, True, 240, "center")
                label(d, 5, 55, "No jobs visible to this user", 11, False, 240, "center")
            else:
                for row, j in enumerate(jobs[self.queue_page*2:self.queue_page*2+2]):
                    y = 21+row*27
                    label(d, 5, y, "#" + str(j["id"]) + " " + (j["name"] or "Print job"),
                          11, True, 173)
                    label(d, 180, y, JOB_STATES.get(j["state"], "Unknown"), 10,
                          True, 65, "right")
                    detail = " / ".join(v for v in (j["printer"].replace("_", " "), j["owner"]) if v)
                    if j["pages"] is not None and j["done"] is not None:
                        detail += "  " + str(j["done"]) + "/" + str(j["pages"]) + " impressions"
                    label(d, 5, y+13, detail or "Details unavailable", 9, False, 240)
                    if row == 0:
                        d.line((5, 46, 244, 46), fill=0)
            button(d, 3, 77, 60, 21, "< PREV")
            label(d, 65, 83, str(self.queue_page+1) + "/" +
                  str(max(1, (len(jobs)+1)//2)), 11, True, 120, "center")
            button(d, 187, 77, 60, 21, "NEXT >")
        elif self.tab == 2:
            if p:
                label(d, 5, 21, p["name"].replace("_", " "), 12, True, 240)
                accepting = {True: "Yes", False: "No", None: "Unknown"}[p["accepting"]]
                label(d, 5, 38, "State: " + printer_status(p), 11, True, 132)
                label(d, 139, 38, "Accepts: " + accepting, 10, False, 108)
                label(d, 5, 52, "Queue count: " + (str(p["count"]) if p["count"] is not None else "?"),
                      10, False, 240)
                label(d, 5, 65, reason_text(p) if p["reasons"] else p["message"] or "No issues reported",
                      10, False, 240)
            else:
                label(d, 5, 37, "No printer available", 15, True, 240, "center")
            button(d, 3, 77, 60, 21, "< PREV")
            label(d, 65, 83, (str(pi+1)+"/"+str(len(s["printers"]))) if p else "0/0",
                  11, True, 120, "center")
            button(d, 187, 77, 60, 21, "NEXT >")
        elif self.tab == 3:
            def pair(y, key, value):
                label(d, 5, y, key, 10, True, 75)
                label(d, 82, y, value, 10, False, 163)
            pair(23, "Host / IP", sysinfo.get("host", "?") + " / " + sysinfo.get("ip", "?"))
            pair(38, "CPU / RAM", sysinfo.get("temp", "?") + " / " + sysinfo.get("ram", "?"))
            pair(53, "Uptime", sysinfo.get("uptime", "?"))
            pair(68, "CUPS server", "Local socket" if cfg.get("connection") == "local" else cfg["host"] + ":" + str(cfg["port"]))
            last = sysinfo.get("last_ok", s.get("last_good") or s.get("timestamp"))
            pair(83, "Last OK", datetime.fromtimestamp(last).strftime("%H:%M") if last else "Never")
        else:
            self.setup.render(d, s, cfg, self.diagnostics)
        for i, t in enumerate(TABS):
            button(d, i*50, 99, 50, 23, t, self.tab == i, 9)
        return ImageOps.invert(image.convert("L")).convert("1") if cfg.get("invert") else image


def calibration_image():
    im = Image.new("1", (250, 122), 255)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 249, 121), outline=0)
    for x, y, title in [(4, 4, "TL"), (204, 4, "TR"), (4, 90, "BL"), (204, 90, "BR")]:
        button(d, x, y, 42, 28, title, True, 12)
    label(d, 48, 34, "TOUCH TEST", 13, True, 154, "center")
    label(d, 48, 53, "Tap each corner", 11, False, 154, "center")
    label(d, 48, 68, "Check terminal output", 10, False, 154, "center")
    return im
