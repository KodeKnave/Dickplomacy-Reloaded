"""Regression tests for blunt damage in realistic battle casualties."""
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent.parent
MISSION_TEMPLATES = ROOT / "source" / "module_mission_templates.py"


def _realistic_wounding_source():
    source = MISSION_TEMPLATES.read_text(encoding="cp1254")
    match = re.search(
        r"(?ms)^realistic_wounding\s*=\s*\(ti_on_agent_hit,.*?^\s{2}\]\)",
        source,
    )
    assert match, "realistic_wounding hit trigger was not found"
    return match.group(0)


def _casualty_resolution_source():
    source = MISSION_TEMPLATES.read_text(encoding="cp1254")
    start = source.index("killed_or_wounded = (")
    end = source.index("\nmorale_triggers =", start)
    return source[start:end]


def test_realistic_wounding_marks_blunt_hits_as_knockouts():
    hit_trigger = _realistic_wounding_source()

    assert '(store_trigger_param, ":missile_item", 5)' in hit_trigger
    assert 'agent_get_wielded_item, ":weapon_item", ":dealer_agent_id", 0' in hit_trigger
    assert 'item_get_swing_damage_type, ":damage_type", ":weapon_item"' in hit_trigger
    assert 'item_get_thrust_damage_type, ":damage_type", ":weapon_item"' in hit_trigger
    assert '(eq, ":damage_type", blunt)' in hit_trigger
    assert 'agent_set_slot, ":inflicted_agent_id", slot_agent_last_damage, 10' in hit_trigger


def test_casualty_resolution_maps_damage_at_most_ten_to_wounded():
    casualty_handler = _casualty_resolution_source()
    low_damage_branch = re.search(
        r"(?s)\(le, \":last_damage\", 10\).*?\(else_try\)",
        casualty_handler,
    )

    assert low_damage_branch, "low-damage casualty branch was not found"
    assert '(assign, ":is_wounded", 1)' in low_damage_branch.group(0)
    assert '(set_trigger_result, 2)' in low_damage_branch.group(0)


def test_non_blunt_hits_keep_the_damage_based_casualty_value():
    hit_trigger = _realistic_wounding_source()
    blunt_write = hit_trigger.index(
        'agent_set_slot, ":inflicted_agent_id", slot_agent_last_damage, 10'
    )
    preceding_damage_write = hit_trigger.rfind(
        'agent_set_slot, ":inflicted_agent_id", slot_agent_last_damage, ":inflicted_damage"',
        0,
        blunt_write,
    )

    assert preceding_damage_write >= 0
    assert '(eq, ":is_blunt_hit", 1)' in hit_trigger[preceding_damage_write:blunt_write]
