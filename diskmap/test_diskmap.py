import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from diskmap import report, snapshot


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        nested = self.root / "子目录"
        nested.mkdir()
        (nested / "copy.txt").write_bytes(b"abc")
        (self.root / "source.TXT").write_bytes(b"abc")
        (self.root / "other.txt").write_bytes(b"xyz")
        (self.root / "empty").touch()

    def test_threshold_does_not_change_totals(self):
        data = snapshot(self.root, 4)
        self.assertEqual((data["total"], data["count"], data["files"]), (9, 4, []))
        self.assertIn([".txt", 9, 3], data["types"])
        self.assertEqual(data["dirs"][0][1:3], [3, 1])

    def test_hash_is_opt_in_and_checks_content(self):
        self.assertFalse(snapshot(self.root, 0)["dups"])
        (group,) = snapshot(self.root, 0, True)["dups"]
        self.assertEqual({Path(p).name for p in group[1]}, {"source.TXT", "copy.txt"})

    def test_escape(self):
        data = snapshot(self.root, 0)
        data["errors"].append("</script><script>bad()")
        html = report(data)
        self.assertNotIn("<script>bad()", html)
        self.assertNotIn("%%DATA%%", html)

    def test_cli_refuses_overwrite(self):
        out = self.root / "local.html"
        cmd = [sys.executable, "diskmap.py", str(self.root), "--output", str(out)]
        subprocess.run(cmd, check=True, capture_output=True)
        first = out.read_bytes()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual(out.read_bytes(), first)
