"""Minimal compatibility guard for the Team2 account-events contract."""

from pathlib import Path

import yaml

CONTRACT_PATH = (
    Path(__file__).resolve().parents[2]
    / "intern2_sgod_uth_2026_account_data_scientists_team2"
    / "contracts"
    / "account_events.odcs.yaml"
)
TEAM1_FIELDS = {
    "source",
    "event_id",
    "account_key",
    "session_key",
    "action_type",
    "event_time",
    "source_event_time",
    "event_time_status",
    "client_browser",
    "client_os",
    "network_key",
    "geo_country",
}


def test_team2_account_events_contract_exposes_minimum_team1_interface() -> None:
    contract = yaml.safe_load(CONTRACT_PATH.read_text(encoding="utf-8"))

    assert contract["id"] == "account_security.account_events"
    assert contract["version"] == "0.6.1"

    account_events = next(
        schema_object
        for schema_object in contract["schema"]
        if schema_object["name"] == "account_events"
    )
    properties = {
        property_definition["name"]: property_definition
        for property_definition in account_events["properties"]
    }

    assert TEAM1_FIELDS <= properties.keys()
    action_values = {enum_item["value"] for enum_item in properties["action_type"]["enum"]}
    assert {"login", "logout"} <= action_values
