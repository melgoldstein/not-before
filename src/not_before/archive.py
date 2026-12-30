"""The newspaper archive: files with a known day of birth whose hashes turn up in repositories.

When kidnappers prove that a photo is new, they hold up today's newspaper. A lockfile does the same without wanting
to: it holds the SHA-512 or SHA-256 of every package file, and nobody except its publisher can know the hash of a file
before the file exists. Some packages work like a daily or a weekly paper: botocore comes out on almost every working
day, caniuse-lite about once a week, and very many lockfiles hold them.

The archive is one text file inside this package. tools/print_archive.py makes it from the public registries:

    >npm caniuse-lite
    1.0.30001620 1715842051 589bd8b0e8ddd7f0
    version      published  first 8 bytes of its hashes

Only the hash counts. The version that a lockfile writes next to it is not read, because anybody can write that.
"""
from __future__ import annotations

import binascii
import gzip
import re
from dataclasses import dataclass
from importlib import resources
from typing import Iterable

# npm, pnpm, Bun and Yarn 1 write "sha512-" and base64, or 40 hex digits; Python lockfiles write 64 hex digits.
# Yarn 2 and newer writes a checksum of its own packing, which no registry knows.
_HASH = re.compile(rb"sha(?:512|1)-([A-Za-z0-9+/]{27,86})|(?<![0-9A-Za-z])([0-9a-f]{40}(?:[0-9a-f]{24}(?:[0-9a-f]{64})?)?)(?![0-9A-Za-z])")


@dataclass(frozen=True)
class Issue:
    time: int              # published, seconds since 1970, as the registry says
    name: str              # "npm caniuse-lite"
    version: str


class Archive:
    def __init__(self, lines: Iterable[str]):
        self._by_hash: dict[bytes, Issue] = {}
        self.names: list[str] = []
        self.last = 0                                  # the newest issue that the archive knows
        name = ""
        for line in lines:
            line = line.strip()
            if line.startswith(">"):
                name = line[1:]
                self.names.append(name)
            elif line and not line.startswith("#"):
                version, time, *hashes = line.split(" ")
                issue = Issue(int(time), name, version)
                self.last = max(self.last, issue.time)
                for h in hashes:
                    key = bytes.fromhex(h)
                    old = self._by_hash.get(key)
                    if old is None or issue.time < old.time:   # the same file twice: its first day counts
                        self._by_hash[key] = issue

    def __len__(self) -> int:
        return len(self._by_hash)

    @classmethod
    def load(cls, path: str | None = None) -> "Archive":
        """The archive from a file that tools/print_archive.py wrote, or the one that is built in."""
        with open(path, "rb") if path else resources.files(__package__).joinpath("archive.txt.gz").open("rb") as f:
            with gzip.open(f, "rt", encoding="ascii") as text:
                return cls(text)

    def newest(self, line: bytes) -> Issue | None:
        """The newest known file whose hash stands in this line."""
        best = None
        for m in _HASH.finditer(line):
            # 8 bytes are enough: among ten million different hashes the chance of a wrong hit is below one in a million
            key = binascii.a2b_base64(m[1][:12])[:8] if m[1] else bytes.fromhex(m[2][:16].decode())
            issue = self._by_hash.get(key)
            if issue and (best is None or issue.time > best.time):
                best = issue
        return best
