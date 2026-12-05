"""Contract constraints shared by record rejection and snapshot validation."""

from __future__ import annotations

import math

from absg_data.infrastructure.database import ident, literal


def schema_conditions(prop: dict) -> list[str]:
    """Compile the same property constraints for record rejection and final checks."""
    name = ident(prop["name"])
    conditions = []
    if prop.get("required"):
        conditions.append(f"{name} IS NULL")
    if prop.get("enum"):
        conditions.append(
            f"({name} IS NOT NULL AND {name} NOT IN "
            f"({','.join(literal(x['value']) for x in prop['enum'])}))"
        )
    for option, value in prop.get("logicalTypeOptions", {}).items():
        if option == "pattern":
            conditions.append(
                f"({name} IS NOT NULL AND NOT regexp_full_match({name},{literal(value)}))"
            )
        elif option == "minimum":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("invalid_contract_minimum")
            if not math.isfinite(value):
                raise ValueError("invalid_contract_minimum")
            conditions.append(f"{name}<{value!r}")
    return conditions
