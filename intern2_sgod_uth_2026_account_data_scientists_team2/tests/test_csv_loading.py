"""The shared CSV loader keeps file order without the memory-heavy single-threaded reader."""

import gzip

import pytest
from absg_data.infrastructure.database import connect
from absg_data.ingestion.readers import load_csv

READER = {
    "format": "csv",
    "encoding": "utf-8",
    "delimiter": ",",
    "quotechar": '"',
    "header": False,
    "compression": "gzip",
}
ROWS = 600_000


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "log.csv.gz"
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        for i in range(ROWS):
            stream.write(f"{i},user{i % 977}@DOM1,C{i % 1301}\n")
    return path


def test_record_ordinal_follows_file_order_on_a_parallel_connection(tmp_path, source):
    connection = connect(tmp_path / "spill", memory="1GB", threads=4)
    rejected = load_csv(connection, "rows", source, READER, ["seq", "user", "host"], "rejects")
    mismatched, total, low, high = connection.execute(
        "SELECT count(*) FILTER (WHERE CAST(seq AS BIGINT) + 1 <> rn), count(*), min(rn), max(rn) "
        "FROM rows"
    ).fetchone()
    assert (rejected, mismatched, total, low, high) == (0, 0, ROWS, 1, ROWS)
    # The connection-wide setting is restored after the load.
    setting = connection.execute("SELECT current_setting('preserve_insertion_order')").fetchone()
    assert setting == (False,)


def test_limit_keeps_the_first_records_and_rejects_are_counted(tmp_path, source):
    connection = connect(tmp_path / "spill", threads=4)
    load_csv(connection, "head", source, READER, ["seq", "user", "host"], "r1", limit=1000)
    assert connection.execute(
        "SELECT min(seq::INT), max(seq::INT), max(rn) FROM head"
    ).fetchone() == (
        0,
        999,
        1000,
    )
    broken = tmp_path / "broken.csv.gz"
    with gzip.open(broken, "wt", encoding="utf-8", newline="") as stream:
        stream.write("1,a,b\n2,a\n3,a,b\n4,a,b,c\n")
    assert load_csv(connection, "broken", broken, READER, ["seq", "user", "host"], "r2") == 2
    assert connection.execute("SELECT list(rn), list(seq) FROM broken").fetchone() == (
        [1, 2],
        ["1", "3"],
    )


def test_doubled_quotes_inside_quoted_fields_are_values_not_rejects(tmp_path):
    # Shape of the RBA user agents the reader once rejected: doubled quotes appear only after
    # the rows DuckDB samples to detect the dialect, so the escape must be declared.
    path = tmp_path / "agents.csv"
    lines = [f'{i},"Mozilla/5.0 (X11) Gecko/{i}",ok' for i in range(60_000)]
    lines[51234] = '51234,"Mozilla/5.0 %}x\'/<a1b""",ok'
    lines[54321] = '54321,"say ""hi"" twice",ok'
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    reader = {**READER, "compression": "none"}
    connection = connect(tmp_path / "spill", threads=2)
    assert load_csv(connection, "agents", path, reader, ["seq", "agent", "tail"], "r") == 0
    assert connection.execute(
        "SELECT agent FROM agents WHERE seq IN ('51234','54321') ORDER BY rn"
    ).fetchall() == [("Mozilla/5.0 %}x'/<a1b\"",), ('say "hi" twice',)]
