"""Offline export from a reviewed list, never from a recursive directory copy."""

import argparse
import hashlib
import re
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
FORBIDDEN = (
    r"(?i)(?:[/]users/|[/]home/|[A-Z]:\\Users\\|file[:]//|[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,})",
    r"(?i)(?:gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{20,}|AKIA[A-Z0-9]{16})",
    r"(?i)(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:bearer|basic)\s+[a-z0-9+/_=-]{16,})",
    r"(?i)(?:api[_-]?key|access[_-]?token|password|client_secret)\s*[=:]\s*['\x22]?[a-z0-9.+/_=-]{5,}",
    r"(?i)(?:join\.slack\.com|hooks\.slack\.com|drive\.google\.com|dropbox\.com)",
    r"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b",
    r"(?i)\b[0-9a-f]{32}\b",
)
ALLOWED = re.compile(
    r"(?:\.gitignore|LICENSE|CITATION\.cff|README\.md|requirements\.txt|\.github/workflows/tests\.yml|release\.py|PUBLIC_FILES"
    r"|docs/(?:[a-z-]+\.md|dependencies\.csv)|locks/[a-z]+\.lock"
    r"|(?:tests|phenoblast|transit|transit/stages)/[a-z_]+\.py"
    r"|phenoblast/(?:record\.schema|example)\.json)"
)


def inspect(name, payload):
    if not ALLOWED.fullmatch(name) or b"\0" in payload or len(payload) > 200_000:
        raise ValueError("Unexpected path or binary content")
    data = payload.decode("utf-8")
    if any(re.search(rule, name + "\n" + data) for rule in FORBIDDEN):
        raise ValueError(f"Privacy review required for {name}")
    for url in re.findall(r'https?://[^\s<>"\x27)]+', data):
        parsed = urlsplit(url)
        if (
            parsed.username
            or parsed.query
            or parsed.fragment
            or parsed.scheme != "https"
        ):
            raise ValueError(f"Unexpected URL in {name}")
    if name.endswith(".lock") and not all(
        re.fullmatch(r"[A-Za-z0-9._-]+==[A-Za-z0-9._+-]+", line)
        for line in data.splitlines()
    ):
        raise ValueError("Only exact package pins allowed")
    return data


def collect():
    paths = (ROOT / "PUBLIC_FILES").read_text().splitlines()
    if paths != sorted(set(paths)) or "PUBLIC_FILES" not in paths:
        raise ValueError("Expected unique, sorted manifest")
    result = {}
    for name in paths:
        file = ROOT / name
        if not ALLOWED.fullmatch(name) or file.resolve() != file or not file.is_file():
            raise ValueError("Missing, linked or unapproved file")
        data = file.read_bytes()
        inspect(name, data)
        result[name] = data
    return result


def export(archive, files):
    archive = archive.resolve()
    if archive.is_relative_to(ROOT) or archive.suffix != ".zip":
        raise ValueError("Write to a new ZIP outside the repository")
    with zipfile.ZipFile(archive, "x") as out:
        for path, data in files.items():
            entry = zipfile.ZipInfo(
                "exoplanet-transit-qc/" + path, (1980, 1, 1, 0, 0, 0)
            )
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            out.writestr(
                entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9
            )
    with zipfile.ZipFile(archive) as z:
        if z.testzip() or z.namelist() != ["exoplanet-transit-qc/" + p for p in files]:
            raise ValueError("Archive mismatch")
        for name, data in files.items():
            if z.read("exoplanet-transit-qc/" + name) != data:
                raise ValueError("Member mismatch")
    print(hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    files = collect()
    print(len(files), "text files checked. Manual review still required.")
    if args.zip:
        export(args.zip, files)
