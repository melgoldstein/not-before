"""Reading hashes out of lockfile lines."""
import base64

from helpers import PAPER, archive, sri

from not_before.archive import Archive


def found(line):
    issue = archive().newest(line.encode())
    return issue and issue.version


def test_it_reads_the_hash_and_not_the_version():
    assert found(f'+      "integrity": "{sri(7)}",') == "1.0.7"
    assert found(f'+  daily@1.0.55: "{sri(7)}"') == "1.0.7"
    assert found('+      "version": "1.0.55",') is None


def test_all_ways_to_write_a_hash():
    assert found(f"+    resolution: {{integrity: {sri(9)}}}") == "1.0.9"                                    # pnpm
    assert found(f'+    {{ url = "https://x/y.whl", hash = "sha256:{PAPER[9][:32].hex()}" }},') == "1.0.9"  # uv
    assert found(f"+    --hash=sha256:{PAPER[9][:32].hex()} \\") == "1.0.9"                                 # pip
    assert found(f"+  resolved \"https://x/daily-1.0.9.tgz#{PAPER[9][:20].hex()}\"") == "1.0.9"             # old yarn
    assert found(f'+      "integrity": "sha1-{base64.b64encode(PAPER[9][:20]).decode()}",') == "1.0.9"      # old npm
    assert found(f'+      "sha512:{PAPER[9].hex()}"') == "1.0.9"                                            # 128 hex digits


def test_the_newest_of_several_counts():
    assert found(f"+{sri(3)} {sri(30)} {sri(12)}") == "1.0.30"


def test_a_part_of_a_longer_number_is_no_hash():
    assert found("+" + PAPER[9][:20].hex() + "ab") is None
    assert found("+x" + PAPER[9][:20].hex()) is None


def test_a_file_that_was_published_twice_counts_from_its_first_day():
    a = Archive([">npm x", "3.0 900 00000000000000aa", "2.0 500 00000000000000aa", "1.0 100 00000000000000aa", "1.1 200 00000000000000aa"])
    assert a.newest(b"+" + b"00000000000000aa" + b"0" * 24).time == 100 and a.last == 900


def test_the_real_archive_is_complete():
    a = Archive.load()
    assert len(a.names) == 80 and len(a) > 40_000
    real = b'+      "integrity": "sha512-UVJyE9MttOsBQIDKw1skb9nAwQuR5wuGD3+82K6JgJlm/Y+KI92oNsMNGZCYdDsVtRHSak0pcV5Dno5+4jh9sw=="'
    assert a.newest(real).name == "npm acorn"
