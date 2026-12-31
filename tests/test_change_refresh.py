"""Exercise the real UI loop's redraw decisions without GPIO or a CUPS server."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main
from hardware import Hat
from sample_data import sample, SYSTEM
from settings import ConfigStore, load_config, ROOT
from PIL import Image


class SimulatedStop:
    """A clock and step counter advanced by the real event loop's wait()."""
    def __init__(self, steps):
        self.steps = steps
        self.index = 0
        self.stopped = False

    def is_set(self):
        return self.stopped or self.index >= len(self.steps)

    def set(self):
        self.stopped = True

    def wait(self, _seconds):
        self.index += 1

    def current(self):
        return self.steps[min(self.index, len(self.steps)-1)]


def step(clock, generation, scenario="idle", tap=None):
    data = sample(scenario)
    # A successful poll has a different timestamp even if no displayed data changes.
    if data["connected"]:
        data["timestamp"] = data["last_good"] = clock
    event = (0, 0, tap) if tap is not None else None
    return (clock, generation, data, event)


class ChangeRefreshTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(ROOT/"config.example.ini")

    def simulate(self, steps, store=None):
        stop = SimulatedStop(steps)
        hat = Mock()
        worker = Mock()
        worker.read.side_effect = lambda: stop.current()[1:3]
        hat.tap.side_effect = lambda: stop.current()[3]
        sends = []
        hat.show.side_effect = lambda image, **kw: sends.append(
            (stop.current()[0], image.tobytes(), kw))
        with TemporaryDirectory() as tmp, \
             patch.object(main, "ROOT", Path(tmp)), \
             patch.object(main, "Poller", return_value=worker), \
             patch("hardware.Hat", return_value=hat), \
             patch.object(main.time, "monotonic", side_effect=lambda: stop.current()[0]), \
             patch.object(main, "get_system", side_effect=lambda _cfg: deepcopy(SYSTEM)) as sys_sample:
            main.run(self.cfg, SimpleNamespace(touch_test=False, once=False), stop, store)
        return sends, hat, worker, sys_sample

    def test_default_zero(self):
        self.assertEqual(self.cfg["min_auto"], 0)
        self.assertEqual(self.cfg["poll"], 5)

    def test_48_hours_unchanged_does_not_refresh(self):
        sends, hat, _, _ = self.simulate([
            step(100, 1), step(105, 2), step(400, 3),
            step(86500, 4), step(172900, 5), step(172905, 6),
        ])
        self.assertEqual([s[0] for s in sends], [100])
        self.assertEqual(hat.sleep_if_idle.call_count, 6)
        hat.close.assert_called_once()

    def test_visible_state_changes_refresh_without_delay(self):
        sends, _, _, _ = self.simulate([
            step(100, 1), step(105, 2, "printing"), step(110, 3),
            step(115, 4, "error"), step(120, 5, "offline"),
            step(125, 6), step(130, 7),
        ])
        self.assertEqual([s[0] for s in sends], [100, 105, 110, 115, 120, 125])
        self.assertEqual(len(set(s[1] for s in sends)), 4)

    def test_setup_query_never_forces_identical_frame(self):
        sends, _, worker, _ = self.simulate([
            step(100, 1), step(101, 1, tap=(225,110)),
            step(102, 1, tap=(60,84)), step(103, 1, tap=(125,55)),
            step(104, 2), step(105, 2, tap=(225,110)),
            step(106, 3), step(107, 3, tap=(25,110)),
        ])
        self.assertEqual([s[0] for s in sends], [100,101,102,103,104,107])
        # One immediate request from CHECK CUPS NOW, one wake at shutdown.
        self.assertEqual(worker.trigger.call_count, 2)
        self.assertTrue(all(not s[2].get("force_full", False) for s in sends))

    def test_explicit_full_refresh_only(self):
        sends, _, _, _ = self.simulate([
            step(100, 1), step(101, 1, tap=(225,110)),
            step(102, 1, tap=(60,84)), step(103, 1, tap=(225,30)),
            step(104, 1, tap=(125,55)), step(105, 2), step(86500, 3)
        ])
        self.assertEqual([x[0] for x in sends], [100,101,102,103,104])
        self.assertEqual(sends[-1][2], {"force_full": True})
        self.assertEqual(sends[-1][1], sends[-2][1])

    def test_display_save_and_connection_save(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"config.ini"
            path.write_bytes((ROOT/"config.example.ini").read_bytes())
            store = ConfigStore(path)
            sends, _, worker, _ = self.simulate([
                step(100,1), step(101,1,tap=(225,110)),
                step(102,1,tap=(185,38)), # Display
                step(103,1,tap=(225,55)), # min_auto 2
                step(104,1,tap=(180,85)), # save
                step(105,1,tap=(60,85)),  # back to Setup
                step(106,1,tap=(60,38)),  # CUPS
                step(107,1,tap=(225,55)), # local socket
                step(108,1,tap=(180,85)), # save
                step(109,2)
            ],store)
            self.assertEqual(load_config(path)["min_auto"],2)
            self.assertEqual(load_config(path)["connection"],"local")
            worker.reconfigure.assert_called_once()
            self.assertEqual(len([i for i in sends if i[2].get("force_full")]),0)

    def test_system_page_ignores_clock_and_poll_timestamps(self):
        sends, _, _, sys_sample = self.simulate([
            step(100, 1), step(101, 1, tap=(175,110)),
            step(160, 2), step(86500, 3), step(172900, 4),
            step(172905, 5, "offline"), step(172910, 6),
        ])
        # Only arrival on SYSTEM and the real connectivity transitions update it.
        self.assertEqual([s[0] for s in sends], [100,101,172905,172910])
        self.assertEqual(sys_sample.call_count, 3)

    def test_optional_rate_limit_flushes_only_changed_frame(self):
        self.cfg["min_auto"] = 15
        sends, _, _, _ = self.simulate([
            step(100, 1), step(105, 2, "printing"),
            step(110, 2, "printing"), step(115, 2, "printing"),
            step(130, 3, "printing"),
        ])
        self.assertEqual([s[0] for s in sends], [100,115])

    def test_full_refresh_after_partial_count_not_elapsed_time(self):
        h = Hat.__new__(Hat)
        h.epd = Mock(FULL_UPDATE=0, PART_UPDATE=1)
        h.epd.init.return_value = 0
        h.cfg = self.cfg
        h.awake = True
        h.partial_count = 0
        h.last_full = 1
        h.last_refresh = 1
        img = Image.new("1", (250,122), 255)
        with patch("hardware.time.monotonic", return_value=172900):
            h.show(img)
            h.epd.displayPartial_Wait.assert_called_once()
            h.epd.displayPartBaseImage.assert_not_called()
            h.partial_count = self.cfg["full_after"]
            h.show(img)
            h.epd.displayPartBaseImage.assert_called_once()
        self.assertEqual(h.partial_count, 0)


if __name__ == "__main__":
    unittest.main()
