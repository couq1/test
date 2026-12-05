from datetime import datetime, timedelta

import duckdb
from absg_data.infrastructure.database import literal
from absg_data.research.feature_validation import validate_sample
from absg_data.research.features import attach_events, feature_query, reference_values


def feature_spec():
    return {
        "numeric_comparison": {"absolute_tolerance": 1e-12, "relative_tolerance": 1e-10},
        "features": [
            {"id": "history", "operation": "history_count", "warmup": 0},
            {
                "id": "networks",
                "operation": "distinct_previous",
                "input": "network_key",
                "window_events": 2,
                "warmup": 2,
            },
            {
                "id": "failures",
                "operation": "ratio_previous",
                "input": "outcome",
                "window_events": 2,
                "warmup": 2,
                "known_values": ["success", "failure"],
                "numerator_values": ["failure"],
            },
            {"id": "new_network", "operation": "new_value", "input": "network_key", "warmup": 1},
        ],
    }


def rows():
    start = datetime(2020, 1, 1)
    values = [
        ("a", 0, "n1", "failure"),
        ("a", 1, "n2", "success"),
        ("a", 1, "n3", "failure"),
        ("b", 0, "n2", "success"),
        ("a", 2, "n1", "success"),
        ("a", 3, None, "unknown"),
        (None, 4, "n1", "success"),
    ]
    return [
        {
            "event_id": str(i),
            "account_key": account,
            "source_event_time": (start + timedelta(seconds=second)).isoformat(),
            "_ts": start + timedelta(seconds=second),
            "_ordinal": i,
            "_position": i + 1,
            "network_key": network,
            "outcome": outcome,
        }
        for i, (account, second, network, outcome) in enumerate(values)
    ]


def computed(data):
    with duckdb.connect() as connection:
        connection.execute(
            "CREATE TABLE events(event_id VARCHAR,account_key "
            "VARCHAR,source_event_time VARCHAR,_ts TIMESTAMP,_ordinal "
            "BIGINT,_position BIGINT,network_key VARCHAR,outcome VARCHAR)"
        )
        connection.executemany(
            "INSERT INTO events VALUES (?,?,?,?,?,?,?,?)", [list(row.values()) for row in data]
        )
        cursor = connection.execute(feature_query(feature_spec()))
        names = [c[0] for c in cursor.description]
        return {
            row["event_id"]: row
            for row in (dict(zip(names, v, strict=True)) for v in cursor.fetchall())
        }


def test_features_match_independent_reference_with_ties_and_missing():
    data = rows()
    actual = computed(data)
    for row in data:
        expected = reference_values(data, row, feature_spec())
        for name, value in expected.items():
            assert actual[row["event_id"]][name] == value
    assert actual["1"]["history"] == actual["2"]["history"] == 1
    assert actual["4"]["networks"] == 2
    assert actual["4"]["failures"] == 0.5
    assert actual["5"]["new_network"] is None
    assert actual["6"]["history__status"] == "missing_account"


def test_appending_future_does_not_change_past_features():
    data = rows()
    earlier = computed(data)
    future = {
        **data[0],
        "event_id": "future",
        "_ts": datetime(2030, 1, 1),
        "source_event_time": "2030-01-01T00:00:00",
        "_ordinal": 100,
        "_position": 101,
        "network_key": "never-seen",
        "outcome": "failure",
    }
    after = computed(data + [future])
    assert {key: after[key] for key in earlier} == earlier


def test_streaming_oracle_handles_ties_missing_and_detects_wrong_values():
    data = rows()
    with duckdb.connect() as connection:
        connection.execute(
            "CREATE TABLE events(event_id VARCHAR,account_key "
            "VARCHAR,source_event_time VARCHAR,_ts TIMESTAMP,_ordinal "
            "BIGINT,_position BIGINT,network_key VARCHAR,outcome VARCHAR)"
        )
        connection.executemany(
            "INSERT INTO events VALUES (?,?,?,?,?,?,?,?)", [list(r.values()) for r in data]
        )
        connection.execute("CREATE TABLE feature_values AS " + feature_query(feature_spec()))
        valid = validate_sample(connection, feature_spec(), size=len(data))
        assert valid["checked_rows"] == len(data)
        assert valid["mismatched_rows"] == 0
        connection.execute("DROP TABLE validation_ids")
        connection.execute(
            "UPDATE feature_values SET history=history+1 WHERE account_key IS NOT NULL"
        )
        invalid = validate_sample(connection, feature_spec(), size=len(data))
        assert invalid["mismatched_rows"] == len(data) - 1


def test_pinned_file_order_and_count_queries_do_not_sort(tmp_path):
    paths = [tmp_path / "z.parquet", tmp_path / "a.parquet"]
    with duckdb.connect() as connection:
        for name, path in zip(["first", "second"], paths, strict=True):
            connection.execute(
                f"COPY (SELECT {literal(name)} AS event_id,'account' AS account_key,"
                "'2020-01-01 00:00:00.000' AS source_event_time) "
                f"TO {literal(str(path))} (FORMAT parquet)",
            )
        attach_events(connection, paths, "%Y-%m-%d %H:%M:%S.%f")
        assert connection.execute(
            "SELECT event_id,_ordinal,_position FROM events ORDER BY _position"
        ).fetchall() == [("first", 1, 1), ("second", 2, 2)]
        plan = connection.execute(
            "EXPLAIN SELECT count(*),count(account_key) FROM events_input"
        ).fetchone()[1]
        assert "WINDOW" not in plan
