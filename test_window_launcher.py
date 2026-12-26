"""Offline tests for the normal window launcher; no real scan is started."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


LAUNCHER = Path(__file__).resolve().with_name("local_radar_window.pyw")


class WindowLauncherTests(unittest.TestCase):
    def run_isolated(self, source, *args):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "app folder"
            root.mkdir()
            launcher = root / LAUNCHER.name
            launcher.write_bytes(LAUNCHER.read_bytes())
            (root / "local_radar_gui.py").write_text(source, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(launcher), *args],
                cwd=tmp, capture_output=True, text=True, timeout=10
            )
            log = (root / "output" / "launcher.log").read_text(encoding="utf-8")
            return result, log

    def test_self_check_does_not_run_gui(self):
        result, log = self.run_isolated(
            "raise AssertionError('GUI was launched')", "--self-check"
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("window launcher: OK", log)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    def test_runs_gui_from_project_directory_and_logs(self):
        result, log = self.run_isolated(
            "from pathlib import Path\nimport sys\n"
            "assert __name__ == '__main__'\n"
            "assert Path.cwd() == Path(__file__).resolve().parent\n"
            "print('GUI started')\nprint('stderr logged', file=sys.stderr)\n"
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("GUI started", log)
        self.assertIn("stderr logged", log)
        self.assertEqual(result.stdout + result.stderr, "")


if __name__ == "__main__":
    unittest.main()
