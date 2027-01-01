"""Validate locally. A command field is always inert text."""

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = json.loads(Path(__file__).with_name("record.schema.json").read_text())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def validate(record, root=None):
    VALIDATOR.validate(record)
    json.dumps(record, allow_nan=False)
    day = date.fromisoformat(record["recorded_on"])
    if any(date.fromisoformat(s["accessed"]) > day for s in record["sources"]):
        raise ValueError("Source access postdates record")
    if record["hypothesis"]["endpoint"] not in [
        r["endpoint"] for r in record["results"]
    ]:
        raise ValueError("Missing primary endpoint")
    for result in record["results"]:
        u = result["uncertainty"]
        if "lower" in u and u["lower"] > u["upper"]:
            raise ValueError("Inverted interval")
        if result["estimate"] is None and u["kind"] != "unavailable":
            raise ValueError("Missing estimate requires an explanation")
        if result["estimate"] is None and result["classification"] in (
            "pass",
            "marginal",
        ):
            raise ValueError("Missing estimate cannot pass")
    if root:
        base = Path(root).resolve()
        for lock in record["reproduction"]["environment_locks"]:
            file = (base / lock["path"]).resolve()
            if (
                not file.is_relative_to(base)
                or hashlib.sha256(file.read_bytes()).hexdigest() != lock["sha256"]
            ):
                raise ValueError("Lock mismatch")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", type=Path)
    ap.add_argument("--root", type=Path)
    args = ap.parse_args()
    validate(json.loads(args.file.read_text()), args.root)
    print("OK")
