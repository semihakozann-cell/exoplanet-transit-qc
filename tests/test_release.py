import csv
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

import release
from transit.integrity import digest, separate, verify


class ReleaseTests(unittest.TestCase):
    def test_archive(self):
        files = release.collect()
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / n for n in ["a.zip", "b.zip"])
            release.export(a, files)
            release.export(b, files)
            self.assertEqual(digest(a), digest(b))
            self.assertRaises(FileExistsError, release.export, b, files)
            with zipfile.ZipFile(a) as z:
                self.assertEqual(len(z.namelist()), len(files))

    def test_deny(self):
        for filename in [
            "../README.md",
            "data/raw.FITS",
            ".env",
            "docs/field.zip",
            "transit/stages/secret.key",
            "records/inits.json",
            ".git/config",
        ]:
            with self.subTest(filename=filename):
                self.assertRaises(ValueError, release.inspect, filename, b"")
        for payload in [
            b"secret" + b"@host.test",
            b"/Us" + b"ers/test/a",
            b"ghp_" + b"a" * 30,
            b"https" + b"://test.invalid/?demo=foo",
            b"https" + b"://me:test@invalid",
            b"f" * 32,
            b"\x00",
        ]:
            self.assertRaises(ValueError, release.inspect, "README.md", payload)
        self.assertRaises(ValueError, release.inspect, "locks/test.lock", b"lib>=1")

    def test_inventory(self):
        inventory = list(
            csv.DictReader(
                io.StringIO((release.ROOT / "docs/dependencies.csv").read_text())
            )
        )
        rows = [(r["environment"], r["package"], r["version"]) for r in inventory]
        pins = [
            (f.stem, *s.split("=="))
            for f in (release.ROOT / "locks").glob("*.lock")
            for s in f.read_text().splitlines()
        ]
        self.assertCountEqual(rows, pins)
        self.assertIn(("exotic", "exotic", "4.3.1"), pins)

    def test_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            p = base / "x"
            p.write_bytes(b"a")
            (base / "SHA256SUMS").write_text(digest(p) + "  x\n")
            self.assertEqual(verify(base), 1)
            self.assertRaises(ValueError, separate, base, base / "inside")
            self.assertRaises(ValueError, separate, base, release.ROOT / "new")
            p.write_bytes(b"b")
            self.assertRaises(ValueError, verify, base)
            p.unlink()
            p.symlink_to(base / "SHA256SUMS")
            self.assertRaises(ValueError, verify, base)
