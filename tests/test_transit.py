"""Synthetic fixtures test the file interface only, not the transit hypothesis."""

import csv
import gzip
import hashlib
import json
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from transit.figures import CASES, read
from transit.replay import unpack


class TransitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = self.base = Path(self.tmp.name)
        run = base / "run_001"
        qa = base / "qa"
        (run / "products/temp").mkdir(parents=True)
        (qa / "tests").mkdir(parents=True)
        self.native = run / "products/temp/FinalLightCurve_synthetic.csv"
        self.a = np.zeros((67, 6))
        self.a[:, 0] = np.linspace(99.9, 100.1, 67)
        self.a[:, 2:5] = [1.0, 0.01, 1.0]
        np.savetxt(self.native, self.a, delimiter=",")
        with (qa / "measurements.csv").open("w") as stream:
            w = csv.writer(stream)
            cols = [f"col{i}" for i in range(24)]
            values = [0] * 24
            cols[5], cols[9], cols[12] = "alt_hdr", "offset_min", "exotic_bjd_tdb"
            cols[20:] = ["flux", "error", "model", "residual"]
            w.writerow(cols)
            for t in self.a[:, 0]:
                values[5], values[9], values[12] = 30, (t - 100) * 1440, t
                values[20:] = [1, 0.01, 1, 0]
                w.writerow(values)
        (qa / "metrics.json").write_text('{"expected_bjd":100}')
        with (qa / "intervals.csv").open("w") as stream:
            w = csv.writer(stream)
            w.writerow("case oc16 oc50 oc84 k16 k50 k84".split())
            for i, name in enumerate(CASES):
                w.writerow([name, 0, 0, 0, 0.1, 0.1, 0.1])
                path = qa / "tests" / (name + ".npz") if i else run / "posterior.npz"
                np.savez(path, samples=np.tile([0.1, 100, 81, 0], (8, 1)))

    def test_consistent(self):
        obs, q = read(self.base)
        self.assertEqual((len(obs), q.shape), (67, (13, 2, 3)))

    def test_curve_defects(self):
        for index, value in ((0, self.a[1, 0]), (2, 0.9), (3, 0), (4, np.nan)):
            changed = self.a.copy()
            changed[0, index] = value
            np.savetxt(self.native, changed, delimiter=",")
            self.assertRaises((ValueError, AssertionError), read, self.base)

    def test_posterior_changed(self):
        np.savez(self.base / "qa/tests/K3.npz", samples=np.zeros((8, 4)))
        self.assertRaises(AssertionError, read, self.base)

    def test_archive(self):
        raw = self.base / "raw"
        raw.mkdir()
        path = raw / "source.zip"
        run = self.base / "run_001"
        (run / "science").mkdir()
        (run / "darks").mkdir()
        with (
            zipfile.ZipFile(path, "w") as z,
            (run / "inventory.csv").open("w") as stream,
        ):
            w = csv.writer(stream)
            w.writerow(["sha256_fits", "file", "kind"])
            for i in range(69):
                payload = str(i).encode()
                z.writestr(f"nested/{i}.fits.gz", gzip.compress(payload))
                w.writerow(
                    [
                        hashlib.sha256(payload).hexdigest(),
                        f"{i}.fits",
                        "science" if i < 67 else "darks",
                    ]
                )
        (run / "summary.json").write_text(
            json.dumps(
                dict(input_zip_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            )
        )
        unpack(self.base, self.base)
        self.assertEqual(len(list((run / "science").glob("*.fits"))), 67)
        self.assertRaises(FileExistsError, unpack, self.base, self.base)
