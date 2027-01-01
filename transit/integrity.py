"""Verify a trusted, externally held archive before reading scientific inputs."""

import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def separate(source, destination):
    src, dst = (Path(p).resolve() for p in (source, destination))
    require(
        src.is_dir() and not src.is_relative_to(ROOT), "Keep input outside repository"
    )
    require(
        not dst.is_relative_to(src) and not dst.is_relative_to(ROOT),
        "Choose an external output directory outside the archive",
    )
    require(not dst.exists(), "Destination must be new")
    return src, dst


def verify(folder):
    manifest = folder / "SHA256SUMS"
    require(not manifest.is_symlink(), "Manifest must be local")
    seen = set()
    for line in manifest.read_text().splitlines():
        checksum, name = line.split("  ", 1)
        path = folder / name
        require(
            re.fullmatch("[0-9a-f]{64}", checksum)
            and name not in seen
            and path.resolve() == path
            and path.is_relative_to(folder)
            and path.is_file()
            and digest(path) == checksum,
            "Integrity failure",
        )
        seen.add(name)
    tree = list(folder.rglob("*"))
    require(not any(p.is_symlink() for p in tree), "No symlinks")
    files = {p.relative_to(folder).as_posix() for p in tree if p.is_file()}
    require(files == seen | {"SHA256SUMS"}, "Archive contains extra or missing files")
    return len(seen)
