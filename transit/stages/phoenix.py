"""Use the PHOENIX server HTTPS listing for LDTk's vis-lowres cache."""

import concurrent.futures
import hashlib
import os
import pickle
import re
import subprocess
import urllib.parse
from pathlib import Path

from astropy.io import fits

root = Path(os.getenv("LDTK_ROOT", str(Path.home() / ".ldtk")))
root.mkdir(exist_ok=True, parents=True)
base = "https://phoenix.astro.physik.uni-goettingen.de/data/SpecInt50FITS/PHOENIX-ACES-AGSS-COND-SPECINT-2011/"


def fetch(url):
    return subprocess.check_output(
        ["curl", "-fsSL", "--retry", "3", "--max-time", "80", url]
    )


def listing(z):
    html = fetch(base + urllib.parse.quote(z) + "/").decode()
    names = [
        urllib.parse.unquote(n) for n in re.findall(r'href="(lte[^/"]+\.fits)"', html)
    ]
    print(z, len(names), flush=True)
    assert len(names) > 100
    return z, names


def item(zn):
    z, n = zn
    url = base + urllib.parse.quote(z + "/" + n)
    p = root / "cache_vis-lowres" / z / n
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_bytes(fetch(url))
    with fits.open(p) as h:
        assert h[0].data.size > 1000
    return (hashlib.sha256(p.read_bytes()).hexdigest(), url)


with concurrent.futures.ThreadPoolExecutor(4) as pool:
    index = dict(pool.map(listing, ["Z-0.0", "Z-1.0", "Z+0.5"]))
    sel = [
        (z, n)
        for z in index
        for n in index[z]
        if 5400 <= int(n[3:8]) <= 5900 and n[8:13] in ["-4.50", "-5.00"]
    ]
    print("available models", len(sel))
    assert len(sel) >= 35, len(sel)
    records = list(pool.map(item, sel))
    for x in records:
        print(*x)
    (root / "server_file_list_vis-lowres.pkl").write_bytes(pickle.dumps(index))
