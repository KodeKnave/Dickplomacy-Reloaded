"""Static regression checks for the siege work on fix_besiege."""
from __future__ import annotations

import re
from pathlib import Path

from tests._helpers import collect_constants


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"


def _read(relative: str) -> str:
    return (SOURCE / relative).read_text(encoding="cp1254")


def test_siege_slots_are_distinct_and_outside_existing_custom_armor_range():
    constants = collect_constants("module_constants.py")
    siege_slots = {
        name: constants[name]
        for name in (
            "slot_center_blockaded",
            "slot_center_has_armeria",
            "slot_center_has_almacen_provisiones",
            "slot_center_has_defensas",
        )
    }

    assert len(set(siege_slots.values())) == len(siege_slots), siege_slots
    assert min(siege_slots.values()) > constants["slot_center_improvement_end_hour"]
    assert min(siege_slots.values()) >= constants["slot_troop_helm_slots_end"]


def test_blockade_multiplier_is_applied_to_center_food_consumption():
    constants = collect_constants("module_constants.py")
    assert constants["siege_blockade_multiplier"] == 150

    source = _read("scripts/center_get_food_consumption.py")
    assert re.search(
        r"party_slot_eq,\s*\":center_no\",\s*slot_center_blockaded,\s*1",
        source,
    )
    assert "(val_mul, \":food_consumption\", siege_blockade_multiplier)" in source
    assert "(val_div, \":food_consumption\", 100)" in source


def test_player_can_start_siege_without_party_power_gate():
    source = _read("game_menus/mnu_castle_outside.py")
    assert "## spec 5: respeta cheat" not in source
    assert "## spec 5: solo bloquea fresh start" not in source


def test_ai_siege_assignment_requires_power_advantage_and_center_cap():
    source = _read("scripts/process_hero_ai.py")
    check = source[source.index("## spec 5 step 2: AI power check"):]
    check = check[: check.index("(try_begin),")]

    assert check.count("(val_mul, \":center_cached_strength\", 3)") == 1
    assert check.count("(val_mul, \":center_cached_strength\", 2)") == 1
    assert '(lt, ":center_cached_strength", ":party_cached_strength")' in check
    assert '(lt, ":center_cached_strength", 750)' in check


def test_distance_trigger_is_registered_and_does_not_auto_start_assault():
    module = _read("module_simple_triggers.py")
    trigger = _read("simple_triggers/check_besiege_distance.py")

    assert "from simple_triggers.check_besiege_distance import check_besiege_distance_simple_triggers" in module
    assert "simple_triggers.extend(check_besiege_distance_simple_triggers)" in module
    assert "(0.25," in trigger
    assert "raid_distance / 2" in trigger
    assert "raid_distance / 3" in trigger
    assert '"mnu_castle_besiege"' not in trigger
    assert "encounter_attack" not in trigger


def test_siege_defender_upgrade_metadata_has_costs_and_descriptions():
    constants = collect_constants("module_constants.py")
    expected_days = {
        "siege_armeria_build_days": 10,
        "siege_almacen_provisiones_build_days": 7,
        "siege_defensas_build_days": 12,
    }
    for name, days in expected_days.items():
        assert constants[name] == days

    assert constants["siege_armeria_cost"] > 0
    assert constants["siege_almacen_provisiones_cost"] > 0
    assert constants["siege_defensas_cost"] > 0

    details = _read("scripts/get_improvement_details.py")
    for slot_name in (
        "slot_center_has_armeria",
        "slot_center_has_almacen_provisiones",
        "slot_center_has_defensas",
    ):
        assert f"eq, \":improvement_no\", {slot_name}" in details
