"""Deterministic software fixture. No external data or credentials."""

import hashlib
import json
import statistics as stats
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def example():
    # Paired, integer-valued toy readings in ms.
    a = [12, 15, 12, 14, 15, 13, 18, 14]
    b = [11, 13, 12, 11, 14, 12, 16, 12]
    payload = json.dumps([a, b], separators=(",", ":")).encode()
    diff = [x - y for x, y in zip(a, b)]
    lock = "locks/records.lock"
    root = Path(__file__).resolve().parents[1]
    return dict(
        schema_version="1.0.0",
        record_id="SYN-paired-v1",
        recorded_on="2027-01-01",
        project="PhenoBlast",
        scope="synthetic",
        hypothesis=dict(
            statement="The average paired difference in time (A minus B) is positive.",
            alternative="The average difference is at most zero.",
            endpoint="A-B",
            decision_rule="Describe the sign of the sample mean.",
            timing="exploratory",
            registration=None,
        ),
        sources=[
            dict(
                identifier="phenoblast/example.py",
                version="1",
                provider="Local synthetic example",
                accessed="2027-01-01",
                access="synthetic",
                rights="MIT",
                redistribution="allowed",
                sha256=sha(payload),
            )
        ],
        method=dict(
            name="statistics.mean",
            version="Python 3.12",
            seed=None,
            parameters=[dict(name="ddof", value="1", unit="1")],
            procedure="Pair A and B in order, then compute the mean and sample standard deviation of the differences.",
        ),
        conditions=dict(
            design="Eight simulated pairs",
            unit_of_analysis="pair",
            n=len(diff),
            controls=["A is the reference series"],
            exclusions="None",
            settings=[dict(name="Resolution", value="1", unit="ms")],
        ),
        results=[
            dict(
                endpoint="A-B",
                estimate=stats.mean(diff),
                unit="ms",
                statistic="Arithmetic mean of paired differences",
                uncertainty=dict(
                    kind="sd",
                    method="Sample standard deviation of differences, n−1 denominator",
                    value=stats.stdev(diff),
                ),
                classification="pass",
                interpretation="The simulated sample has a positive mean difference.",
            )
        ],
        quality=dict(
            data="pass",
            inference="inconclusive",
            rationale=["The software check passed."],
            limitations=[
                "The example describes the simulated sample only. SD measures dispersion across pairs."
            ],
        ),
        github=dict(state="unpublished", repository=None, tag=None, commit=None),
        reproduction=dict(
            runtime="Python 3.12.16",
            environment_locks=[dict(path=lock, sha256=sha((root / lock).read_bytes()))],
            commands=[
                "python -m phenoblast.example",
                "python -m phenoblast.validate phenoblast/example.json",
            ],
            expected_outputs=["One JSON record on standard output"],
            check="Output matches example.json with a mean difference of 1.5 ms.",
        ),
        disclosure=dict(
            visibility="public_candidate",
            contains_private_data=False,
            review="All inputs are synthetic.",
        ),
    )


if __name__ == "__main__":
    print(json.dumps(example(), ensure_ascii=False, indent=2, allow_nan=False))
