"""Schema and row-reading regressions on synthetic, in-memory relations only."""

import duckdb
import pytest
from absg_data.infrastructure.database import fetch_required_row, ident
from absg_data.ingestion.contract_checks import contract_checks
from absg_data.ingestion.validation import schema_conditions as _schema_conditions


@pytest.mark.parametrize(
    ("sql_type", "constraints", "values", "invalid_ordinals"),
    [
        ("VARCHAR", {"required": True}, [None, "", "ok"], [0]),
        ("VARCHAR", {"enum": [{"value": "ok"}]}, [None, "ok", "other"], [2]),
        (
            "VARCHAR",
            {"logicalTypeOptions": {"pattern": "[A-Z]{2}"}},
            [None, "OK", "ok", "OKAY"],
            [2, 3],
        ),
        ("BIGINT", {"logicalTypeOptions": {"minimum": 0}}, [None, -1, 0, 1], [1]),
        (
            "VARCHAR",
            {
                "required": True,
                "enum": [{"value": "OK"}, {"value": "bad"}],
                "logicalTypeOptions": {"pattern": "[A-Z]{2}"},
            },
            [None, "OK", "bad", "OTHER"],
            [0, 2, 3],
        ),
        ("VARCHAR", {}, [None, "anything"], []),
    ],
)
def test_schema_rejection_and_final_checks_use_identical_constraints(
    sql_type, constraints, values, invalid_ordinals
):
    prop = {"name": 'observed"value', **constraints}
    contract = {"schema": [{"name": "records", "properties": [prop]}]}
    conditions = _schema_conditions(prop)
    predicate = " OR ".join(conditions) or "false"
    with duckdb.connect() as connection:
        connection.execute(
            f"CREATE TABLE records(ordinal INTEGER, {ident(prop['name'])} {sql_type})"
        )
        connection.executemany("INSERT INTO records VALUES (?,?)", list(enumerate(values)))
        actual = connection.execute(
            f"SELECT ordinal FROM records WHERE {predicate} ORDER BY ordinal"
        ).fetchall()
        assert [row[0] for row in actual] == invalid_ordinals
        if invalid_ordinals:
            with pytest.raises(ValueError, match="^contract_schema_failed$"):
                contract_checks(connection, contract, "records")
        connection.execute(f"DELETE FROM records WHERE {predicate}")
        checks = contract_checks(connection, contract, "records")
        assert checks == ({f"schema.records.{prop['name']}": 0} if conditions else {})


def test_required_row_preserves_null_and_zero_and_rejects_an_absent_row():
    with duckdb.connect() as connection:
        assert fetch_required_row(connection.execute("SELECT NULL")) == (None,)
        result = connection.execute("SELECT count(*) FROM (SELECT 1 WHERE false)")
        assert fetch_required_row(result) == (0,)
        with pytest.raises(RuntimeError, match="^query_returned_no_row$"):
            fetch_required_row(connection.execute("SELECT 1 WHERE false"))
