"""Check EXOTIC module identity against official PyPI wheel and project pins."""

import hashlib
import importlib.metadata as md
import json
import platform
import sys
import zipfile
from pathlib import Path

wheel = next(Path("sources").glob("exotic-*.whl"))
digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
assert digest == "b938ab4ffea84602b83fe01f8754883f791480dda7156bbcea2f0cafe3ef51b2"
assert any(
    d["digests"]["sha256"] == digest
    for d in json.loads(Path("sources/pypi.json").read_text())["urls"]
)
assert md.version("exotic") == "4.3.1"
print(sys.version, platform.platform(), platform.machine(), digest, sep="\n")
with zipfile.ZipFile(wheel) as z:
    for n in z.namelist():
        if n.endswith(".py"):
            b = Path(md.distribution("exotic").locate_file(n)).read_bytes()
            assert b == z.read(n), n
            print(n, hashlib.sha256(b).hexdigest())
for line in (
    (Path(__file__).resolve().parents[2] / "locks/exotic.lock").read_text().splitlines()
):
    name, version = line.split("==")
    assert md.version(name) == version, (name, md.version(name), version)
print("All locked distributions verified.")
