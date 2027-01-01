import json
import unittest
from pathlib import Path

import yaml
from jsonschema import ValidationError

from phenoblast.example import example
from phenoblast.validate import validate

ROOT = Path(__file__).resolve().parents[1]


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.record = example()

    def rejected(self):
        self.assertRaises((ValidationError, ValueError), validate, self.record, ROOT)

    def test_example(self):
        self.assertEqual(
            self.record, json.loads((ROOT / "phenoblast/example.json").read_text())
        )
        self.assertEqual(self.record["results"][0]["estimate"], 1.5)
        validate(self.record, ROOT)

    def test_required(self):
        for field in self.record:
            partial = {k: v for k, v in self.record.items() if k != field}
            self.assertRaises(ValidationError, validate, partial)

    def test_release(self):
        git = self.record["github"]
        git["state"] = "released"
        self.rejected()
        git.update(
            repository="https://github.com/example/example", tag="v1", commit="a" * 40
        )
        validate(self.record)
        git["commit"] = "HEAD"
        self.rejected()

    def test_interval(self):
        r = self.record["results"][0]
        r["uncertainty"] = dict(
            kind="credible", level=0.68, lower=3, upper=1, method="test"
        )
        self.rejected()
        r["uncertainty"]["lower"] = 0
        validate(self.record)
        r["uncertainty"]["level"] = 68
        self.rejected()

    def test_missing(self):
        r = self.record["results"][0]
        r.update(estimate=None, classification="invalid")
        self.rejected()
        r["uncertainty"] = dict(kind="unavailable", reason="Missing measurement")
        validate(self.record)

    def test_private(self):
        self.record["disclosure"]["contains_private_data"] = True
        self.rejected()

    def test_lock(self):
        self.record["reproduction"]["environment_locks"][0]["sha256"] = "a" * 64
        self.rejected()

    def test_registration(self):
        self.record["hypothesis"]["timing"] = "preregistered"
        self.rejected()

    def test_dates(self):
        self.record["recorded_on"] = "2026-02-30"
        self.rejected()

    def test_citation(self):
        c = yaml.safe_load((ROOT / "CITATION.cff").read_text())
        self.assertTrue(all(c[k] for k in ("authors", "message", "title")))
        self.assertEqual(c["cff-version"], "1.2.0")
        self.assertEqual(c["license"], "MIT")
        self.assertEqual(
            c["repository-code"],
            "https://github.com/semihakozann-cell/exoplanet-transit-qc",
        )
        self.assertEqual(
            c["authors"], [{"given-names": "Semiha", "family-names": "Kozan"}]
        )
