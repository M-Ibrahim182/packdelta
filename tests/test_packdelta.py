import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import packdelta as pd


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def build(self, name, entries):
        path = self.root / name
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            for key, value in entries.items():
                archive.writestr(key, value)
        return pd.scan(path)

    def test_accounting(self):
        old = self.build("old.apk", {"a": "a", "b": "b", "c": "c"})
        new = self.build("new.apk", {"a": "a"*10000, "b": "b", "d": ""})
        result = pd.compare(old, new)
        self.assertEqual({r["status"] for r in result["rows"]}, {"added", "removed", "resized"})
        self.assertEqual(len(result["rows"]), 3)
        self.assertLess(new[2]["a"], 10000)
        self.assertEqual(sum(r["delta"] for r in result["rows"]) + result["overhead"], new[1]-old[1])

    def test_empty(self):
        empty = self.build("empty.aab", {})
        self.assertEqual(pd.compare(empty, empty)["rows"], [])

    def test_overhead(self):
        self.assertEqual(pd.compare(("a", 20, {}), ("b", 30, {}))["overhead"], 10)

    def test_hostile_filename(self):
        new = self.build("new.zip", {"</script><script>alert(1)": "x"})
        page = pd.render(pd.compare(("a", 0, {}), new))
        self.assertNotIn("</script><script>", page)
        self.assertIn(r"\u003c/script>", page)

    def test_budget(self):
        for limit, code in [(8912896, 0), (8912895, 1)]:
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pd.main(["--demo", "--json", "--max-growth", str(limit)]), code)
            self.assertEqual(json.loads(out.getvalue())["delta"], 8912896)

    def test_invalid_zip(self):
        path = self.root / "bad.apk"
        path.write_bytes(b"invalid")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
            pd.main([str(path)]*2)
        self.assertEqual(err.exception.code, 2)

    def test_preserve_existing_file(self):
        path = self.root / "existing.html"
        path.write_text("keep")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            pd.main(["--demo", "--html", str(path)])
        self.assertEqual(path.read_text(), "keep")
