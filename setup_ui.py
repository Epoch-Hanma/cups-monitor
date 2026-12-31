"""Small, staged touchscreen setup UI. No hardware or file I/O."""
from settings import TABS

CUPS_FIELDS = [
    ("connection", "Connection", ("tls", "local")),
    ("host", "CUPS host", None),
    ("port", "CUPS port", None),
    ("poll", "CUPS polling", (2, 5, 10, 15, 30, 60)),
    ("timeout", "Query timeout", (3, 5, 12, 20, 30, 60, 120)),
    ("printer", "Printer filter", None),
    ("show_job_details", "Job name / owner", (False, True)),
]
DISPLAY_FIELDS = [
    ("min_auto", "Refresh minimum", (0, 2, 5, 10, 15, 30, 60, 180, 300)),
    ("full_after", "Full after partials", (5, 10, 20, 30, 40, 50)),
    ("sleep_after", "Panel sleep", (5, 15, 30, 60, 120, 300)),
    ("rotation", "Rotation", (90, 270)),
    ("invert", "Invert screen", (False, True)),
    ("default_screen", "Startup page", TABS),
    ("touch_poll", "Touch polling", (0.02, 0.05, 0.1, 0.2, 0.25)),
]
MAINTENANCE = [
    ("refresh", "CHECK CUPS NOW"), ("full", "FORCE FULL REFRESH"),
    ("diagnostics", "DIAGNOSTICS"), ("touch", "TOUCH TEST"),
    ("restart", "RESTART MONITOR"), ("defaults", "RESET PREFERENCES"),
]
ALPHABET = ("0123456789", "abcdefghij", "klmnopqrst", "uvwxyz.-:_")
ROOT_BUTTONS = ("CUPS", "DISPLAY", "MAINTENANCE", "ABOUT")


class Setup:
    def __init__(self):
        self.page = "menu"
        self.index = 0
        self.draft = None
        self.original = None
        self.message = ""
        self.confirm = None
        self.keyboard = 0
        self.buffer = ""
        self.edit_key = ""
        self.touch_hits = set()
        self.diagnostic_page = 0
        self.test_status = ""
        self.test_generation = None

    @property
    def dirty(self):
        return self.draft is not None and self.draft != self.original

    def open(self, page, cfg):
        self.page, self.index, self.message = page, 0, ""
        self.confirm = None
        self.test_status = ""
        self.draft = dict(cfg) if page in ("cups", "display") else None
        self.original = dict(cfg) if self.draft is not None else None

    def fields(self):
        return CUPS_FIELDS if self.page == "cups" else DISPLAY_FIELDS

    def leave(self, target=None):
        if self.dirty or self.page == "keyboard":
            self.confirm = ("discard", target)
            return "navigate"
        self.page, self.draft, self.original = "menu", None, None
        self.message = ""
        return ("tab", target) if target is not None else "navigate"

    def selected_field(self):
        return self.fields()[self.index]

    @staticmethod
    def opts(key, options, s, value):
        if key == "printer":
            names = s.get("available_printers") or [p["name"] for p in s["printers"]]
            return tuple(dict.fromkeys([""] + list(names) + ([value] if value else [])))
        return options

    @staticmethod
    def cycle(value, options, offset):
        if value not in options:
            return options[0] if offset > 0 else options[-1]
        return options[(options.index(value)+offset) % len(options)]

    def tap(self, x, y, s, cfg):
        if self.confirm:
            if 70 <= y < 98:
                action, target = self.confirm
                self.confirm = None
                if x < 125:
                    return "navigate"
                if action == "discard":
                    self.page, self.draft, self.original = "menu", None, None
                    self.message = ""
                    return ("tab", target) if target is not None else "navigate"
                return action
            return None
        if self.page == "menu":
            if 20 <= y < 60:
                self.open("cups" if x < 125 else "display", cfg)
            elif 62 <= y < 98:
                self.open("maintenance" if x < 125 else "about", cfg)
            else:
                return None
            return "navigate"
        if self.page == "keyboard":
            if 31 <= y < 59:
                chars = ALPHABET[self.keyboard] if self.edit_key == "host" else ALPHABET[0]
                col = min(9, x//25)
                if col < len(chars) and len(self.buffer) < (253 if self.edit_key == "host" else 5):
                    self.buffer += chars[col]
            elif 61 <= y < 80:
                if x < 62 and self.edit_key == "host":
                    self.keyboard = (self.keyboard+1) % len(ALPHABET)
                elif x < 62:
                    return None
                elif x < 125:
                    self.buffer = self.buffer[:-1]
                elif x < 187:
                    self.buffer = ""
                else:
                    self.page, self.message = "cups", ""
            elif 81 <= y < 98:
                if x < 125:
                    self.page, self.message = "cups", ""
                else:
                    from settings import valid_host
                    if self.edit_key == "host" and valid_host(self.buffer):
                        self.draft["host"] = self.buffer
                        self.page, self.message = "cups", ""
                    elif self.edit_key == "port" and self.buffer.isdigit() and 1 <= int(self.buffer) <= 65535:
                        self.draft["port"] = int(self.buffer)
                        self.page, self.message = "cups", ""
                    else:
                        self.message = "Invalid value"
            else:
                return None
            return "navigate"
        if self.page in ("cups", "display"):
            key, _, options = self.selected_field()
            if 20 <= y < 40:
                if x < 40:
                    self.index = (self.index-1) % len(self.fields())
                elif x >= 210:
                    self.index = (self.index+1) % len(self.fields())
                self.message = ""
            elif 43 <= y < 71:
                if key in ("host", "port"):
                    self.edit_key, self.buffer, self.keyboard = key, str(self.draft[key]), 0
                    self.page, self.message = "keyboard", ""
                else:
                    options = self.opts(key, options, s, self.draft[key])
                    if x < 55:
                        self.draft[key] = self.cycle(self.draft[key], options, -1)
                    elif x >= 195:
                        self.draft[key] = self.cycle(self.draft[key], options, 1)
            elif 73 <= y < 98:
                if x < 125:
                    return self.leave()
                return "save" if self.dirty else "navigate"
            else:
                return None
            return "navigate"
        if self.page == "maintenance":
            if 20 <= y < 43:
                if x < 45:
                    self.index = (self.index-1) % len(MAINTENANCE)
                elif x >= 205:
                    self.index = (self.index+1) % len(MAINTENANCE)
            elif 45 <= y < 71:
                action = MAINTENANCE[self.index][0]
                if action in ("restart", "defaults"):
                    self.confirm = (action, None)
                elif action == "diagnostics":
                    self.page, self.diagnostic_page = "diagnostics", 0
                    return "diagnostics"
                elif action == "touch":
                    self.page, self.touch_hits = "touch", set()
                else:
                    return action
            elif 73 <= y < 98:
                return self.leave()
            return "navigate"
        if self.page == "diagnostics":
            if 74 <= y < 98:
                if x < 78:
                    self.page = "maintenance"
                elif x < 171:
                    return "diagnostics"
                else:
                    self.diagnostic_page = (self.diagnostic_page+1)%3
            return "navigate"
        if self.page == "touch":
            if 76 <= y < 98 and 85 <= x < 165:
                self.page = "maintenance"
            elif (3 <= x < 47 or 203 <= x < 247) and (21 <= y < 48 or 70 <= y < 97):
                self.touch_hits.add(("T" if y < 58 else "B") + ("L" if x < 125 else "R"))
            return "navigate"
        if self.page == "about" and 73 <= y < 98:
            return self.leave()
        return None

    def saved(self, cfg, message="Settings saved"):
        self.original = dict(cfg)
        self.draft = dict(cfg)
        self.message = message

    def render(self, d, s, cfg, diagnostics):
        from ui import label, button
        def center(y, value, size=11, bold=False):
            label(d, 4, y, value, size, bold, 242, "center")
        if self.confirm:
            action = self.confirm[0]
            center(27, {"discard":"Discard unsaved settings?", "restart":"Restart monitor?",
                         "defaults":"Reset monitor preferences?"}[action], 13, True)
            center(49, "CUPS queues will not be modified.", 10)
            button(d, 4, 71, 119, 26, "CANCEL")
            button(d, 127, 71, 119, 26, "CONFIRM")
            return
        if self.page == "menu":
            for i, title in enumerate(ROOT_BUTTONS):
                button(d, 3+(i%2)*124, 20+(i//2)*40, 120, 37, title, size=12)
        elif self.page == "keyboard":
            label(d, 3, 20, self.message or (self.buffer[-30:] or "(empty)"), 10, True, 244)
            chars = ALPHABET[self.keyboard] if self.edit_key == "host" else ALPHABET[0]
            for i, ch in enumerate(chars):
                button(d, i*25, 31, 25, 28, ch, size=12)
            for i, title in enumerate(("NEXT KEYS" if self.edit_key == "host" else "NUMERIC", "DEL", "CLEAR", "BACK")):
                button(d, i*62, 61, 62, 19, title, size=9)
            button(d, 3, 81, 120, 17, "CANCEL", size=9)
            button(d, 127, 81, 120, 17, "OK", size=9)
        elif self.page in ("cups", "display"):
            key, title, options = self.selected_field()
            button(d, 3, 20, 37, 20, "<")
            button(d, 210, 20, 37, 20, ">")
            label(d, 42, 25, "{} {}/{}".format(title, self.index+1,len(self.fields())), 10, True, 166,"center")
            value = self.draft[key]
            if key == "connection":
                value = "Local Unix socket" if value == "local" else "TCP + TLS"
            elif key == "printer":
                value = value or "All printers"
            elif isinstance(value, bool):
                value = "On" if value else "Off"
            elif key == "min_auto" and value == 0:
                value = "On change"
            elif key in ("poll","timeout","sleep_after","touch_poll","min_auto"):
                value = format(value,"g")+" sec"
            elif key == "rotation":
                value = str(value)+" deg"
            if key in ("host", "port"):
                label(d, 4, 51, str(value), 11, True, 175, "center")
                button(d, 182, 43, 65, 28, "EDIT", size=10)
            else:
                button(d, 3, 43, 50, 28, "-", size=14)
                button(d, 197, 43, 50, 28, "+", size=14)
                label(d, 55, 51, value, 11, True, 140, "center")
            button(d, 3, 74, 120, 24, "BACK")
            button(d, 127, 74, 120, 24, self.message or ("SAVE *" if self.dirty else "SAVED"), size=9)
        elif self.page == "maintenance":
            button(d, 3, 20, 42, 23, "<")
            button(d, 205, 20, 42, 23, ">")
            center(26, str(self.index+1)+"/"+str(len(MAINTENANCE)), 11, True)
            button(d, 3, 45, 244, 26, MAINTENANCE[self.index][1], size=12)
            button(d, 3, 74, 82, 24, "BACK")
            label(d, 89, 81, self.message or self.test_status, 10, False, 157)
        elif self.page == "diagnostics":
            pages = [
                [("Local CUPS", diagnostics.get("cups","?")), ("Monitor", diagnostics.get("monitor","?")),
                 ("Query", diagnostics.get("query","?"))],
                [("CPU / RAM", diagnostics.get("cpu_ram","?")), ("SD free", diagnostics.get("disk","?")),
                 ("Wi-Fi / IP", diagnostics.get("wifi_ip","?"))],
                [("Last error", diagnostics.get("error","None")), ("Driver", diagnostics.get("driver","?")),
                 ("Network", diagnostics.get("connection","?"))]]
            for i,(key,value) in enumerate(pages[self.diagnostic_page]):
                label(d, 4, 22+i*16, key, 10, True, 72)
                label(d, 78, 22+i*16, value, 10, False, 168)
            button(d, 3, 74, 74, 24, "BACK")
            button(d, 80, 74, 88, 24, "UPDATE")
            button(d, 171, 74, 76, 24, "NEXT >")
        elif self.page == "touch":
            for x,y,name in ((3,21,"TL"),(203,21,"TR"),(3,70,"BL"),(203,70,"BR")):
                button(d,x,y,44,27,name,name in self.touch_hits)
            center(30, "Tap all 4 targets", 11, True)
            center(47, str(len(self.touch_hits))+" / 4 detected", 10)
            button(d,85,76,80,22,"BACK")
        elif self.page == "about":
            from settings import VERSION
            center(23, "CUPS Monitor v"+VERSION, 12, True)
            center(39, "Pi Zero W / Touch e-Paper V4", 10)
            center(52, "Epoch-Hanma + ChatGPT | MIT", 10)
            center(64, "github.com/Epoch-Hanma/cups-monitor", 9)
            button(d,3,76,244,22,"BACK")
