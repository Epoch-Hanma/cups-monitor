from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest
import threading

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from settings import ConfigStore, ROOT, load_config, defaults_for, SOCKET
from ui import View
from setup_ui import Setup
from sample_data import sample, SYSTEM
from cups_query import read_snapshot
from test_monitor import FakeCups
from main import Poller


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(ROOT/"config.example.ini")
        self.s = sample("idle")

    def test_old_config_compatible(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"config.ini"
            path.write_text("\n".join(x for x in (ROOT/"config.example.ini").read_text().splitlines()
                                      if not x.startswith(("connection =", "invert =", "default_screen ="))))
            c = load_config(path)
            self.assertEqual((c["connection"], c["invert"], c["default_screen"]), ("tls", False, "HOME"))

    def test_config_atomic_save_and_conflict(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"config.ini"
            path.write_text((ROOT/"config.example.ini").read_text()+"\n[extra]\nkeep = yes\n")
            store = ConfigStore(path)
            self.cfg.update(poll=15, invert=True, connection="local")
            store.save(self.cfg)
            self.assertEqual(load_config(path), self.cfg)
            self.assertIn("keep = yes", path.read_text())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            saved = path.read_bytes()
            with self.assertRaises(ValueError):
                store.save(dict(self.cfg, port=99999))
            self.assertEqual(path.read_bytes(), saved)
            path.write_bytes(saved+b"\n# Changed outside app\n")
            with self.assertRaises(ValueError):
                store.save(self.cfg)
            self.assertIn("Changed outside", path.read_text())

    def test_staged_save_discard_nav(self):
        v = View()
        v.tap(220,110,self.s,self.cfg)
        v.tap(185,38,self.s,self.cfg)
        self.assertEqual(v.setup.page, "display")
        v.tap(225,55,self.s,self.cfg)
        self.assertEqual(v.setup.draft["min_auto"], 2)
        self.assertEqual(self.cfg["min_auto"], 0)
        self.assertEqual(v.tap(185,85,self.s,self.cfg), "save")
        v.tap(15,110,self.s,self.cfg)
        self.assertEqual(v.tab, 4)
        self.assertEqual(v.setup.confirm[0], "discard")
        v.tap(30,85,self.s,self.cfg)
        self.assertTrue(v.setup.dirty)
        v.tap(15,110,self.s,self.cfg)
        v.tap(185,85,self.s,self.cfg)
        self.assertEqual(v.tab, 0)
        self.assertIsNone(v.setup.draft)

    def test_host_and_port_editor(self):
        setup = Setup()
        setup.open("cups",self.cfg)
        setup.index = 1
        setup.tap(120,55,self.s,self.cfg)
        self.assertEqual(setup.page, "keyboard")
        setup.tap(150,70,self.s,self.cfg)  # clear
        setup.tap(37,45,self.s,self.cfg) # 1
        setup.tap(180,90,self.s,self.cfg)
        self.assertEqual(setup.draft["host"], "1")
        setup.index = 2
        setup.tap(120,55,self.s,self.cfg)
        setup.tap(150,70,self.s,self.cfg)
        setup.tap(180,90,self.s,self.cfg) # invalid
        self.assertEqual(setup.page, "keyboard")
        self.assertEqual(setup.message, "Invalid value")
        setup.tap(160,45,self.s,self.cfg) # 6
        setup.tap(87,45,self.s,self.cfg) # 3
        setup.tap(37,45,self.s,self.cfg) # 1
        setup.tap(180,90,self.s,self.cfg)
        self.assertEqual(setup.draft["port"], 631)

    def test_discovery_includes_filtered_queues(self):
        fake = FakeCups()
        fake.HTTP_ENCRYPT_NEVER = 0
        data = read_snapshot(fake,"server",631,"Other",False,"local")
        self.assertEqual(fake.host, SOCKET)
        self.assertEqual(fake.encryption, 0)
        self.assertEqual(data["available_printers"], ["HP_LaserJet_P2035","Other"])
        self.assertEqual([x["name"] for x in data["printers"]], ["Other"])
        setup = Setup()
        setup.open("cups",dict(self.cfg,printer="Other"))
        setup.index = 5
        setup.tap(225,55,data,self.cfg)
        self.assertEqual(setup.draft["printer"], "")

    def test_default_reset_retains_endpoint(self):
        c = dict(self.cfg, host="printer.local", port=632, printer="A", connection="local",
                 poll=30, driver_path="/example", invert=True, show_job_details=True)
        d = defaults_for(c)
        self.assertEqual([d[k] for k in ("host","port","printer","connection","driver_path")],
                         [c[k] for k in ("host","port","printer","connection","driver_path")])
        self.assertFalse(d["invert"])
        self.assertFalse(d["show_job_details"])
        self.assertEqual(d["poll"],5)

    def test_all_setup_pages_and_inversion(self):
        v = View()
        v.tab=4
        for page in ("menu","cups","display","maintenance","diagnostics","touch","about"):
            v.setup.open(page,self.cfg)
            count = len(v.setup.fields()) if page in ("cups","display") else 1
            for i in range(count):
                v.setup.index=i
                im=v.render(self.s,SYSTEM,self.cfg)
                inverse=v.render(self.s,SYSTEM,dict(self.cfg,invert=True))
                self.assertEqual(im.size,(250,122))
                self.assertEqual(inverse.size,im.size)
                self.assertEqual(inverse.getpixel((0,0)),255-im.getpixel((0,0)))

    def test_confirmation_and_touch_targets(self):
        setup=Setup()
        setup.open("maintenance",self.cfg)
        setup.index=4
        setup.tap(125,55,self.s,self.cfg)
        self.assertEqual(setup.confirm[0],"restart")
        self.assertEqual(setup.tap(185,85,self.s,self.cfg),"restart")
        setup.index=3
        setup.tap(125,55,self.s,self.cfg)
        setup.tap(125,60,self.s,self.cfg)
        self.assertFalse(setup.touch_hits)
        for pt in ((20,35),(225,35),(20,85),(225,85)):
            setup.tap(*pt,self.s,self.cfg)
        self.assertEqual(len(setup.touch_hits),4)

    def test_reconfigure_rejects_stale_snapshot(self):
        stop = threading.Event()
        started, release, second = threading.Event(), threading.Event(), threading.Event()
        poller = Poller(self.cfg,stop)
        def query(c):
            data = sample("idle")
            if c["host"] == self.cfg["host"]:
                started.set()
                release.wait(2)
                data["printers"][0]["name"] = "STALE"
            else:
                data["printers"][0]["name"] = "NEW"
                second.set()
            return data
        with patch("main.query",side_effect=query):
            poller.start()
            try:
                self.assertTrue(started.wait(1))
                poller.reconfigure(dict(self.cfg, host="new.local"))
                self.assertFalse(poller.read()[1]["connected"])
                release.set()
                self.assertTrue(second.wait(1))
                import time
                deadline=time.monotonic()+1
                while not poller.read()[1]["connected"] and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertEqual(poller.read()[1]["printers"][0]["name"], "NEW")
            finally:
                stop.set()
                release.set()
                poller.trigger()
                poller.thread.join(2)

if __name__=="__main__":
    unittest.main()
