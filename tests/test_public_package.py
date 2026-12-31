"""Public repository defaults must not expose a local deployment."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from settings import load_config, ROOT
import main


class PublicPackageTests(unittest.TestCase):
    def test_public_config_is_local_and_private_by_default(self):
        c = load_config(ROOT / "config.example.ini")
        self.assertEqual(c["host"], "127.0.0.1")
        self.assertEqual(c["port"], 631)
        self.assertFalse(c["show_job_details"])
        self.assertEqual(c["min_auto"], 0)

    def test_preview_ignores_existing_private_config(self):
        with TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            example = (ROOT/"config.example.ini").read_text()
            (temp_root/"config.example.ini").write_text(example)
            (temp_root/"config.ini").write_text(example.replace("127.0.0.1", "192.0.2.42"))
            (temp_root/"VERSION").write_text("0.2.0\n")
            output = temp_root/"previews"
            with patch.object(main, "ROOT", temp_root), \
                 patch.object(sys, "argv", ["main.py", "--preview", str(output)]), \
                 patch.object(main, "preview") as render:
                self.assertEqual(main.main(), 0)
                self.assertEqual(render.call_args[0][0]["host"], "127.0.0.1")

    def test_missing_live_config_reports_error_without_hardware(self):
        with TemporaryDirectory() as tmp:
            temp_root = Path(tmp)
            (temp_root/"VERSION").write_text("0.2.0\n")
            with patch.object(main, "ROOT", temp_root), \
                 patch.object(sys, "argv", ["main.py", "--check"]), \
                 patch.object(main, "query") as query, \
                 self.assertLogs("cups-monitor", level="ERROR"):
                self.assertEqual(main.main(), 1)
                query.assert_not_called()


if __name__ == "__main__":
    unittest.main()
