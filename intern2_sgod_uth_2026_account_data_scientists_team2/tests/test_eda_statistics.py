"""Closed-form expectations for the actual notebook measurement functions."""

import ast
import json
import math
from pathlib import Path

import duckdb
import pytest
from absg_data.infrastructure.database import ident


def functions(connection):
    path = Path(__file__).parents[1] / "notebooks/eda/rba/02_behavior.ipynb"
    notebook = json.loads(path.read_text(encoding="utf-8"))
    namespace = {"con": connection, "N": 8, "HALF": 4, "ident": ident, "math": math}

    def query(sql, parameters=None):
        cursor = connection.execute(sql, parameters or [])
        return [
            dict(zip([c[0] for c in cursor.description], r, strict=True)) for r in cursor.fetchall()
        ]

    namespace["query"] = query
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.FunctionDef) and node.name in {
                "psi",
                "spearman",
                "cramer",
                "theil_u",
                "between_psi",
            }:
                exec(
                    compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace
                )
    return namespace


def test_psi_missing_bin_and_half_count_smoothing_closed_form():
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE values_by_position(_position INTEGER,x DOUBLE)")
        connection.executemany(
            "INSERT INTO values_by_position VALUES (?,?)",
            list(enumerate([0, 0, 1, 1, 0, 1, 1, None], 1)),
        )
        result = functions(connection)["psi"]("values_by_position", "x")
        # Four fixed bins: missing, <=0, <=1, >1. With 0.5 smoothing,
        # vectors differ by +/-1/6; the exact PSI simplifies to ln(5)/6.
        assert result["psi"] == pytest.approx(math.log(5) / 6)
        assert result["bins"] == 4
        assert result["first_n"] == result["second_n"] == 4


def test_psi_constant_and_unobserved_reference_are_distinct():
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE v AS SELECT i+1 AS _position,1.0 AS x FROM range(8) t(i)")
        psi = functions(connection)["psi"]
        assert psi("v", "x")["psi"] == 0
        connection.execute("UPDATE v SET x=NULL WHERE _position<=4")
        result = psi("v", "x")
        assert result["psi"] is None
        assert result["reason"] == "Reference window has no observed values"


def test_average_rank_spearman_and_cramer_have_independent_expectations():
    with duckdb.connect() as connection:
        connection.execute("CREATE TABLE numeric_values(x INTEGER,y INTEGER)")
        connection.executemany("INSERT INTO numeric_values VALUES (?,?)", [(1, 1), (1, 2), (2, 3)])
        functions_by_name = functions(connection)
        assert functions_by_name["spearman"]("numeric_values", "x", "y")["rho"] == pytest.approx(
            math.sqrt(3) / 2
        )
        connection.execute(
            "CREATE TABLE categories AS SELECT 'a' AS x,'yes' AS y UNION ALL SELECT 'b','no'"
        )
        assert functions_by_name["cramer"]("categories", "x", "y")["coefficient"] == 1
        connection.execute("UPDATE categories SET x='a'")
        result = functions_by_name["cramer"]("categories", "x", "y")
        assert result["coefficient"] is None
        assert result["reason"]


def test_conditional_entropy_is_directional_and_constant_target_is_undefined():
    with duckdb.connect() as connection:
        connection.execute("""
            CREATE TABLE categories AS
            SELECT * FROM (VALUES ('a','one'),('b','one'),('c','two'),('d','two')) t(x,y)
        """)
        measured = functions(connection)["theil_u"]("categories", "x", "y")
        assert measured["u_left_given_right"] == pytest.approx(0.5)
        assert measured["u_right_given_left"] == pytest.approx(1)
        connection.execute("UPDATE categories SET y='one'")
        measured = functions(connection)["theil_u"]("categories", "x", "y")
        assert measured["u_right_given_left"] is None
        assert measured["u_left_given_right"] == pytest.approx(0)
