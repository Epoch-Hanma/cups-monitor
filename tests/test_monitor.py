import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cups_query import read_snapshot
from hardware import landscape_point, Hat
from settings import load_config, ROOT
from sample_data import sample, SYSTEM
from ui import View, job_count, printer_status, calibration_image
from main import query


class FakeCups:
    HTTP_ENCRYPT_ALWAYS = 3
    def __init__(self, fail_queue=False):
        self.fail_queue = fail_queue
    def setServer(self, host):
        self.host = host
    def setPort(self, port):
        self.port = port
    def setEncryption(self, encryption):
        self.encryption = encryption
    def setPasswordCB(self, callback):
        assert callback("Password?") is None
    def Connection(self):
        return self
    def getPrinters(self):
        return {"HP_LaserJet_P2035": {
            "printer-state": 3, "printer-state-reasons": ["none"]},
                "Other": {"printer-state": 5}}
    def getPrinterAttributes(self, **kw):
        return {"queued-job-count": 1, "printer-is-accepting-jobs": True}
    def getJobs(self, **kw):
        if self.fail_queue:
            raise RuntimeError("Forbidden")
        return {9: {"job-state": 3, "job-printer-uri":
                     "ipp://host/printers/HP_LaserJet_P2035",
                     "job-name": "sample document", "job-originating-user-name": "operator"},
                10: {"job-state": 5, "job-printer-uri":"ipp://host/printers/Other"}}


class Tests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(ROOT/"config.example.ini")

    def test_cups_filter_and_privacy(self):
        fake = FakeCups()
        data = read_snapshot(fake, "192.0.2.10", 631, "HP_LaserJet_P2035", False)
        self.assertEqual(fake.encryption, fake.HTTP_ENCRYPT_ALWAYS)
        self.assertEqual(len(data["printers"]), 1)
        self.assertEqual(len(data["jobs"]), 1)
        self.assertEqual(data["jobs"][0]["name"], "")
        self.assertEqual(data["printers"][0]["reasons"], [])
        self.assertIs(data["printers"][0]["accepting"], True)

    def test_jobs_sorted_and_permission_error(self):
        data = read_snapshot(FakeCups(), "server", 631)
        self.assertEqual([j["id"] for j in data["jobs"]], [10, 9])
        failing = read_snapshot(FakeCups(True), "server", 631)
        self.assertTrue(failing["connected"])
        self.assertEqual(job_count(failing), "?")

    def test_all_screens(self):
        v = View()
        for scenario in ("idle","printing","error","offline"):
            for v.tab in range(5):
                im = v.render(sample(scenario), SYSTEM, self.cfg)
                self.assertEqual(im.size, (250,122))
                self.assertEqual(im.mode, "1")
        self.assertEqual(calibration_image().size, (250,122))

    def test_queue_navigation(self):
        v = View()
        s = sample("printing")
        self.assertEqual(v.tap(75, 110, s), "navigate")
        self.assertEqual(v.tab, 1)
        v.tap(220, 88, s)
        self.assertEqual(v.queue_page, 1)
        v.render(sample(), SYSTEM, self.cfg)
        self.assertEqual(v.queue_page, 0)
        v.tap(225, 110, s)
        self.assertEqual(v.tap(60, 82, s, self.cfg), "navigate") # Maintenance
        self.assertEqual(v.tap(125, 55, s, self.cfg), "refresh")

    def test_printer_selection(self):
        s = sample()
        s["printers"].append(dict(s["printers"][0], name="Second"))
        v = View()
        v.tab = 2
        v.tap(215, 88, s)
        self.assertEqual(v.select(s)[0]["name"], "Second")
        self.assertEqual(printer_status(sample("error")["printers"][0]), "STOPPED")
        self.assertEqual(printer_status(sample("printing")["printers"][0]), "PRINTING")

    def test_touch_matches_rotation(self):
        from PIL import Image
        for angle in (90,270):
            for x,y in ((0,0),(249,0),(0,121),(249,121),(42,75)):
                im = Image.new("1",(250,122),255)
                im.putpixel((x,y),0)
                rotated = im.rotate(angle, expand=True)
                raw = next((rx,ry) for ry in range(250) for rx in range(122)
                           if rotated.getpixel((rx,ry)) == 0)
                self.assertEqual(landscape_point(*raw,angle),(x,y))
        self.assertIsNone(landscape_point(122,0,90))

    def test_touch_one_press_per_contact(self):
        h = Hat.__new__(Hat)
        h.cfg = self.cfg
        h.pressed = False
        h.last_report = 0
        h.last_touch_error = 0
        statuses = iter([0x81,0x81,0x80,0x81])
        h.gt = SimpleNamespace(GT_Read=lambda reg,n: [next(statuses)] if reg == 0x814e
                              else [0,50,0,100,0,10,0,0],
                              GT_Write=lambda *a: None)
        self.assertEqual(h.tap(),(50,100,(149,50)))
        self.assertIsNone(h.tap())
        self.assertIsNone(h.tap())
        self.assertEqual(h.tap(),(50,100,(149,50)))

    def test_poll_timeout(self):
        import subprocess
        with patch("main.subprocess.run", side_effect=subprocess.TimeoutExpired("query", 12)):
            d = query(self.cfg)
        self.assertFalse(d["connected"])
        self.assertEqual(job_count(d), "?")

    def test_driver_refresh_and_sleep(self):
        from PIL import Image
        from unittest.mock import Mock
        h = Hat.__new__(Hat)
        h.epd = Mock(FULL_UPDATE=0,PART_UPDATE=1)
        h.epd.init.return_value = 0
        h.cfg = self.cfg
        h.awake = True
        h.partial_count = h.last_full = h.last_refresh = 0
        img = Image.new("1",(250,122),255)
        h.show(img)
        h.epd.displayPartBaseImage.assert_called_once()
        self.assertEqual(h.epd.getbuffer.call_args[0][0].size, (122,250))
        h.show(img)
        h.epd.displayPartial_Wait.assert_called_once()
        h.panel_sleep()
        self.assertFalse(h.awake)
        h.show(img)
        self.assertTrue(h.awake)
        self.assertEqual(h.epd.displayPartBaseImage.call_count, 2)


if __name__ == "__main__":
    unittest.main()
