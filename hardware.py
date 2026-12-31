"""Waveshare Touch_e-Paper_HAT V4 / GT1151 adapter."""
import logging
import sys
import time
from pathlib import Path

LOG = logging.getLogger(__name__)


def landscape_point(rx, ry, rotation):
    """Inverse of the explicit Pillow landscape -> native rotation."""
    if not (0 <= rx < 122 and 0 <= ry < 250):
        return None
    return (249 - ry, rx) if rotation == 90 else (ry, 121 - rx)


class Hat:
    def __init__(self, cfg):
        lib = Path(cfg["driver_path"])
        if not (lib / "TP_lib" / "epd2in13_V4.py").is_file():
            raise RuntimeError("Touch HAT V4 driver missing: " + str(lib))
        sys.path.insert(0, str(lib))
        from TP_lib import epd2in13_V4, gt1151, epdconfig
        self.config = epdconfig
        self.epd = epd2in13_V4.EPD()  # establishes I2C address 0x14
        self.gt = gt1151.GT1151()
        self.cfg = cfg
        self.awake = False
        self.closed = False
        self.partial_count = 0
        self.last_full = 0
        self.last_refresh = 0
        self.pressed = False
        self.last_report = 0
        self.last_touch_error = 0
        # Use the board's BUSY semantics with a deadline rather than hanging
        # forever on a stuck BUSY line.
        def wait_busy():
            limit = time.monotonic() + 45
            while epdconfig.digital_read(epdconfig.EPD_BUSY_PIN) == 1:
                if time.monotonic() >= limit:
                    raise TimeoutError("e-Paper BUSY timeout")
                time.sleep(0.01)
        self.epd.ReadBusy = wait_busy
        try:
            self.init_full()
            self.gt.GT_Init()
            # Clear a pending frame left by the demo or an earlier process.
            self.gt.GT_Write(0x814E, 0)
        except BaseException:
            self.close()
            raise

    def init_full(self):
        result = self.epd.init(self.epd.FULL_UPDATE)
        if result not in (0, None):
            raise RuntimeError("V4 full initialization failed: " + str(result))
        self.awake = True

    def show(self, img, force_full=False):
        native = img.rotate(self.cfg["rotation"], expand=True)
        if native.size != (122, 250):
            raise ValueError("Unexpected native image size")
        buffer = self.epd.getbuffer(native)
        if (force_full or not self.awake or not self.last_full or
                self.partial_count >= self.cfg["full_after"]):
            if not self.awake or self.last_full:
                self.init_full()
            self.epd.displayPartBaseImage(buffer)
            result = self.epd.init(self.epd.PART_UPDATE)
            if result not in (0, None):
                raise RuntimeError("V4 partial initialization failed")
            self.partial_count = 0
            self.last_full = time.monotonic()
        else:
            self.epd.displayPartial_Wait(buffer)
            self.partial_count += 1
        self.last_refresh = time.monotonic()

    def sleep_if_idle(self):
        if self.awake and self.last_refresh and (
                time.monotonic() - self.last_refresh >= self.cfg["sleep_after"]):
            self.panel_sleep()

    def panel_sleep(self):
        # TP_lib sleep is separate from Dev_exit (as in the V4 demo).
        # Send the documented panel deep-sleep command directly so that SPI,
        # GPIO and I2C remain available for the independent touch controller.
        if self.awake:
            self.epd.send_command(0x10)
            self.epd.send_data(0x01)
            time.sleep(0.05)
            self.awake = False

    def tap(self):
        """Return one touch-down per contact, using GT1151's ready flag."""
        now = time.monotonic()
        try:
            status = self.gt.GT_Read(0x814E, 1)[0]
            if status & 0x80 == 0:
                # Some firmware does not emit a release frame. Re-arm only
                # once a contact has stopped reporting for a while.
                if self.pressed and now - self.last_report > 0.65:
                    self.pressed = False
                return None
            count = status & 0x0f
            try:
                if not 1 <= count <= 5:
                    self.pressed = False
                    return None
                data = self.gt.GT_Read(0x814F, 8)
                rx = data[1] | (data[2] << 8)
                ry = data[3] | (data[4] << 8)
            finally:
                self.gt.GT_Write(0x814E, 0)
            self.last_report = now
            if self.pressed:
                return None
            self.pressed = True
            point = landscape_point(rx, ry, self.cfg["rotation"])
            return (rx, ry, point) if point is not None else None
        except (OSError, IndexError) as exc:
            if now - self.last_touch_error >= 10:
                LOG.warning("Touch read failed: %s", exc)
                self.last_touch_error = now
            return None

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.panel_sleep()
        except Exception:
            LOG.exception("Panel sleep failed")
        try:
            self.epd.Dev_exit()
        except Exception:
            LOG.exception("Driver cleanup failed")
