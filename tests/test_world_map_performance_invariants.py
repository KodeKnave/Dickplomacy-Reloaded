"""Performance invariants for world-map scripts.

User-reported 2026-10-04: extreme lag while navigating the world map.
This file contains static-analysis tests that detect two common sources
of Warband module lag:
  (1) O(n²) loops (try_for_range nested inside another try_for_range over a
     large range like active_npcs or towns).
  (2) Hot-path opcode bloat: a simple_trigger that runs frequently (every
     few seconds) calling many `store_random` / `call_script` / `is_between`
     ops per iteration.

These are STATIC tests — they count tokens in the .py source. They do not
measure wall-clock time. They detect patterns that are well-known to
cause measurable frame drops on mid-range hardware.

Run with:  python -m pytest tests/test_world_map_performance_invariants.py -v
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from tests._helpers import REPO_ROOT, read_text


SIMPLE_TRIGGERS_DIR = REPO_ROOT / "source" / "simple_triggers"
TRIGGERS_DIR = REPO_ROOT / "source" / "triggers"


def _iter_python_files(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(p for p in directory.glob("*.py") if p.is_file())


def _operation_name(operation: ast.AST) -> str | None:
    """Return the operation name from one module-system operation tuple."""
    if not isinstance(operation, (ast.Tuple, ast.List)) or not operation.elts:
        return None
    return ast.unparse(operation.elts[0])


def _operation_lists(path: Path, *, simple: bool) -> list[tuple[float | None, list[ast.AST]]]:
    """Read each trigger's operation lists, excluding comments by using the AST.

    Module-system files are Python syntax. Parsing their top-level trigger lists
    keeps unrelated triggers and commented-out examples out of each analysis.
    Simple triggers store operations in tuple item 1; manual triggers store
    conditions/actions in their final list items.
    """
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    result: list[tuple[float | None, list[ast.AST]]] = []
    suffix = "simple_triggers" if simple else "triggers"

    def direct_ops(node: ast.AST) -> bool:
        return isinstance(node, (ast.List, ast.Tuple)) and any(
            _operation_name(child) is not None for child in node.elts
        )

    for statement in tree.body:
        if not isinstance(statement, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id.endswith(suffix)
            for target in statement.targets
        ):
            continue
        if not isinstance(statement.value, (ast.List, ast.Tuple)):
            continue
        for trigger in statement.value.elts:
            if not isinstance(trigger, ast.Tuple):
                continue
            fields = trigger.elts
            frequency = None
            if simple and fields and isinstance(fields[0], ast.Constant):
                value = fields[0].value
                frequency = float(value) if isinstance(value, (int, float)) else None
            # In manual trigger tuples, the interval is field 2. It may be a
            # symbolic expression, in which case it is intentionally unknown.
            elif not simple and len(fields) > 2 and isinstance(fields[2], ast.Constant):
                value = fields[2].value
                frequency = float(value) if isinstance(value, (int, float)) else None

            candidates = fields[1:2] if simple else fields[-2:]
            for candidate in candidates:
                if direct_ops(candidate):
                    result.append((frequency, list(candidate.elts)))
    return result


LARGE_RANGE_PREFIXES = (
    "active_npcs", "towns", "villages", "centers", "lords",
    "companions", "heroes", "parties", "factions",
)


def _large_range_loop(op: ast.AST) -> tuple[str, str, str] | None:
    if _operation_name(op) != "try_for_range" or not isinstance(op, ast.Tuple) or len(op.elts) < 4:
        return None
    var, lo, hi = (ast.unparse(part) for part in op.elts[1:4])
    if (lo + hi).lower().startswith(LARGE_RANGE_PREFIXES):
        return var, lo, hi
    return None


def _large_loop_spans(operations: list[ast.AST]) -> list[tuple[int, int, str]]:
    """Return matched large-loop spans using the try-block stack.

    Every `try_end` closes the most recent `try_*` opener, including nested
    try_begin/try_for_* blocks. This avoids the old fixed-character window,
    which incorrectly treated sequential loops as nested.
    """
    stack: list[tuple[str, int]] = []
    spans: list[tuple[int, int, str]] = []
    for index, operation in enumerate(operations):
        name = _operation_name(operation)
        if name and name.startswith("try_") and name != "try_end":
            large = _large_range_loop(operation)
            stack.append(("large:" + large[0] if large else "other", index))
        elif name == "try_end" and stack:
            opener, start = stack.pop()
            if opener.startswith("large:"):
                spans.append((start, index, opener[6:]))
    return spans


HOT_TRIGGER_HOURS = 1.0


def _is_hot(frequency: float | None) -> bool:
    """Limit recurring world-map budgets to triggers firing hourly or faster.

    Daily migration/repair triggers are intentionally outside this hot-path
    budget: their aggregate source size is not the work performed by a
    frequently recurring trigger, and their branches often have version gates.
    """
    return frequency is not None and 0 <= frequency <= HOT_TRIGGER_HOURS


# ---------------------------------------------------------------------------
# Test 1 — Nested try_for_range over a large range
# ---------------------------------------------------------------------------


@pytest.mark.performance
def test_no_nested_loops_over_large_ranges_in_simple_triggers():
    """No simple_trigger may nest a try_for_range inside another over a
    large range (active_npcs, towns, villages, etc.).

    A nested `active_npcs × active_npcs` is O(n²) = ~40000 iterations per
    trigger fire. With a trigger interval of 1 hour, that's 960000
    operations/day. Symptom: visible frame drops while on the world map.

    Only recurring triggers (hourly or faster) are checked. The source is
    parsed as trigger operation lists, so comments and adjacent triggers do
    not count. A loop is nested only when its matching `try_end` encloses the
    other loop's matching `try_end`.
    """
    offenders: list[tuple[str, str, str]] = []  # (file, outer_var, inner_var)
    for path in _iter_python_files(SIMPLE_TRIGGERS_DIR):
        for frequency, operations in _operation_lists(path, simple=True):
            if not _is_hot(frequency):
                continue
            spans = _large_loop_spans(operations)
            for i, (outer_start, outer_end, outer_var) in enumerate(spans):
                for inner_start, inner_end, inner_var in spans[i + 1 :]:
                    if outer_start < inner_start < inner_end < outer_end:
                        offenders.append((str(path.relative_to(REPO_ROOT)), outer_var, inner_var))

    assert not offenders, (
        "Nested try_for_range over LARGE ranges detected (O(n²) hot path):\n"
        + "\n".join(
            f"  {f}: outer :{loop_var} contains inner :{inner_var}"
            for f, loop_var, inner_var in offenders
        )
        + "\n\nFix shape: replace the inner loop with a precomputed map or "
        "filter the outer loop (e.g. only iterate heroes in the player's faction "
        "instead of all active_npcs). See `decide_faction_ai_flag.py` and "
        "`decide_vassal_ai.py` for examples of correctly filtered inner loops."
    )


# ---------------------------------------------------------------------------
# Test 2 — Total try_for_range count per simple_trigger (hot-path budget)
# ---------------------------------------------------------------------------


@pytest.mark.performance
def test_simple_trigger_loop_budget_per_file():
    """A frequently recurring simple_trigger should not contain more than 6
    large-range loops. The budget is per trigger because unrelated triggers
    in one file do not execute in the same firing.

    This is a configurable threshold. Bump it if you legitimately add more
    loops; the goal is to make a refactor that quietly doubles loop count
    fail loudly.
    """
    THRESHOLD = 6
    offenders: list[tuple[str, int]] = []
    for path in _iter_python_files(SIMPLE_TRIGGERS_DIR):
        for frequency, operations in _operation_lists(path, simple=True):
            if not _is_hot(frequency):
                continue
            large_loops = sum(_large_range_loop(op) is not None for op in operations)
            if large_loops > THRESHOLD:
                offenders.append((str(path.relative_to(REPO_ROOT)), large_loops))

    assert not offenders, (
        f"Simple triggers exceeding the {THRESHOLD}-large-loop budget:\n"
        + "\n".join(f"  {f}: {n} large loops" for f, n in offenders)
        + "\n\nEither split the trigger into multiple files with smaller "
        "intervals, or replace one of the loops with a precomputed list."
    )


# ---------------------------------------------------------------------------
# Test 3 — call_script count in common volume per file
# ---------------------------------------------------------------------------


@pytest.mark.performance
def test_simple_trigger_call_script_budget_per_file():
    """A simple_trigger should not call more than 10 distinct scripts.

    Each call_script adds engine dispatch overhead. Many call_scripts in
    a frequently-fired trigger add up.

    Threshold = 10. Adjust if you add more scripts intentionally.
    """
    THRESHOLD = 10
    offenders: list[tuple[str, int, list[str]]] = []
    for path in _iter_python_files(SIMPLE_TRIGGERS_DIR):
        for frequency, operations in _operation_lists(path, simple=True):
            if not _is_hot(frequency):
                continue
            calls = {
                ast.unparse(op.elts[1]).removeprefix('"script_').removesuffix('"')
                for op in operations
                if _operation_name(op) == "call_script"
                and isinstance(op, ast.Tuple) and len(op.elts) > 1
                and isinstance(op.elts[1], ast.Constant)
                and isinstance(op.elts[1].value, str)
                and op.elts[1].value.startswith("script_")
            }
            unique_calls = sorted(calls)
            if len(unique_calls) > THRESHOLD:
                offenders.append((str(path.relative_to(REPO_ROOT)), len(unique_calls), unique_calls))

    assert not offenders, (
        f"Simple triggers exceeding the {THRESHOLD}-call_script budget:\n"
        + "\n".join(
            f"  {f}: {n} scripts -> {calls}"
            for f, n, calls in offenders
        )
    )


# ---------------------------------------------------------------------------
# Test 4 — store_random in simple_triggers
# ---------------------------------------------------------------------------


def _is_random_operation(operation: ast.AST) -> bool:
    name = _operation_name(operation)
    return name in {"store_random", "store_random_in_range"}


@pytest.mark.performance
def test_simple_trigger_store_random_budget():
    """Each simple_trigger should use at most 8 `store_random` ops.

    Random ops are cheap individually but they're a smell: a hot path
    that uses many `store_random` calls is usually doing per-NPC random
    behavior, which can usually be batched.
    """
    THRESHOLD = 8
    offenders: list[tuple[str, int]] = []
    for path in _iter_python_files(SIMPLE_TRIGGERS_DIR):
        for frequency, operations in _operation_lists(path, simple=True):
            if not _is_hot(frequency):
                continue
            n = sum(_is_random_operation(op) for op in operations)
            if n > THRESHOLD:
                offenders.append((str(path.relative_to(REPO_ROOT)), n))

    assert not offenders, (
        f"Simple triggers with >{THRESHOLD} store_random ops:\n"
        + "\n".join(f"  {f}: {n}" for f, n in offenders)
    )


# ---------------------------------------------------------------------------
# Test 5 — store_random_in_range over active_npcs
# ---------------------------------------------------------------------------


@pytest.mark.performance
def test_no_store_random_in_range_within_large_loops_in_simple_triggers():
    """Detect `store_random_in_range` (or any random op) INSIDE a large
    try_for_range loop body. This is a strong indicator of per-NPC
    randomness, which is the worst case for world-map lag.

    Example anti-pattern:
            (try_for_range, ":i", active_npcs_begin, active_npcs_end),
                (store_random_in_range, ":r", 0, 100),
                (troop_set_slot, ":i", slot_x, ":r"),
            (try_end),

    Fix shape: compute one random number per trigger fire and reuse it,
    or batch the slot writes after the loop.
    """
    offenders: list[tuple[str, int]] = []
    for path in _iter_python_files(SIMPLE_TRIGGERS_DIR):
        for frequency, operations in _operation_lists(path, simple=True):
            if not _is_hot(frequency):
                continue
            for start, end, _ in _large_loop_spans(operations):
                randoms = sum(_is_random_operation(op) for op in operations[start + 1 : end])
                if randoms:
                    offenders.append((str(path.relative_to(REPO_ROOT)), randoms))

    assert not offenders, (
        "store_random inside large try_for_range loops (per-NPC random is "
        "the worst-case world-map lag pattern):\n"
        + "\n".join(
            f"  {f}: {n} store_random ops inside large loops"
            for f, n in offenders
        )
        + "\n\nFix shape: hoist `store_random_in_range` BEFORE the loop and "
        "reuse the value, OR move randomness to a one-shot per-cycle "
        "trigger instead of per-NPC."
    )


# ---------------------------------------------------------------------------
# Test 6 — nested try_for_range in triggers/ (manual triggers, called once
# per event but can still be expensive)
# ---------------------------------------------------------------------------


@pytest.mark.performance
def test_no_nested_large_loops_in_manual_triggers():
    """Same rule as Test 1 but for `triggers/` (manual triggers).

    Manual triggers fire less often but they can still block the main
    thread. Same nested-loop rule applies.
    """
    offenders: list[tuple[str, str, str]] = []
    for path in _iter_python_files(TRIGGERS_DIR):
        for frequency, operations in _operation_lists(path, simple=False):
            spans = _large_loop_spans(operations)
            for i, (outer_start, outer_end, outer_var) in enumerate(spans):
                for inner_start, inner_end, inner_var in spans[i + 1 :]:
                    if outer_start < inner_start < inner_end < outer_end:
                        offenders.append((str(path.relative_to(REPO_ROOT)), outer_var, inner_var))

    assert not offenders, (
        "Nested large-range loops in manual triggers:\n"
        + "\n".join(
            f"  {f}: outer :{outer_var} contains inner :{inner_var}"
            for f, outer_var, inner_var in offenders
        )
    )
