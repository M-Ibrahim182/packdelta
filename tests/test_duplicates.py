
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from packdelta import duplicate_assets


class DuplicateTests(unittest.TestCase):
    def test_same_content_with_different_compression(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "new.apk"
            with ZipFile(path, "w") as z:
                z.writestr("b", b"x" * 90000)
                z.writestr("a", b"x" * 90000, compress_type=ZIP_DEFLATED)
                z.writestr("other", b"y" * 90000)
                z.writestr("zero", b"")
                z.writestr("empty", b"")
            self.assertEqual(duplicate_assets(path), [{"bytes_each": 90000, "paths": ["a", "b"]}])
            with self.assertRaises(ValueError):
                duplicate_assets(path, budget=10)
