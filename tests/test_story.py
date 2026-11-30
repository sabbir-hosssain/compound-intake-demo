"""S6.2 (#105): every number the explainer shows lives in viewer/story/facts.json, and each one equals the
cell it names in its source file.

The test parses the sources (results/*.md, docs/HARNESS.md) on its own and compares; no expected value is
written here. A locator names a markdown heading, the first table under it, a row (first-column key) and a
column (header). Without a `pattern` the value is the whole cell. With a `pattern`, the cell must contain the
pattern exactly once, where the pattern is literal text plus one placeholder: `{num}` (a number) or `{text}`
(the shortest text, used with an anchor such as `^`). The captured text must equal the value.

Results entries may also carry `count`, `rate` and `interval` display fields; each must equal the matching
token (`16/19`, `84%`, `[62–94]`) of the same source cell.
"""

import json
import re
from functools import cache
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
FACTS = REPO / "viewer" / "story" / "facts.json"
RESULTS = "results/2026-11-26.md"  # E4: the LIVE run-1 file README cites
HARNESS = "docs/HARNESS.md"
ALLOWED_SOURCE_PREFIXES = ("results/",)
ALLOWED_SOURCE_FILES = (HARNESS,)
REQUIRED_KEYS = ("id", "value", "source", "locator")
LOCATOR_KEYS = {"section", "row", "column", "pattern"}
PLACEHOLDERS = {"{num}": r"(\d+(?:[.,]\d+)*)", "{text}": r"(.+?)"}
TOKENS = {
    "count": r"\d+/\d+",
    "rate": r"\d+%",
    "interval": r"\[\d+–\d+\]",
}
ARCHITECT_TAG = "architect's figure"


# --- source parsing ----------------------------------------------------------------------------------


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


@cache
def _lines(source: str) -> tuple[str, ...]:
    return tuple((REPO / source).read_text(encoding="utf-8").splitlines())


@cache
def _table(source: str, section: str) -> tuple[tuple[str, ...], dict[str, tuple[str, ...]]]:
    """Header and rows (keyed by first cell) of the first table under the heading line `section`."""
    lines = _lines(source)
    starts = [i for i, line in enumerate(lines) if line.strip() == section and line.startswith("#")]
    if len(starts) != 1:
        raise LookupError(f"{source}: expected one heading {section!r}, found {len(starts)}")
    table: list[str] = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith("#"):
            break
        if line.startswith("|"):
            table.append(line)
        elif table:
            break
    if len(table) < 3:
        raise LookupError(f"{source}: no table under {section!r}")
    header = tuple(_cells(table[0]))
    rows: dict[str, tuple[str, ...]] = {}
    for line in table[2:]:
        cells = tuple(_cells(line))
        if len(cells) != len(header):
            raise LookupError(f"{source}: row with {len(cells)} cells under a {len(header)}-column header")
        if cells[0] in rows:
            raise LookupError(f"{source}: duplicate row {cells[0]!r} under {section!r}")
        rows[cells[0]] = cells
    return header, rows


def source_cell(source: str, locator: dict) -> str:
    header, rows = _table(source, locator["section"])
    if locator["column"] not in header:
        raise LookupError(f"{source}: no column {locator['column']!r} under {locator['section']!r}")
    if locator["row"] not in rows:
        raise LookupError(f"{source}: no row {locator['row']!r} under {locator['section']!r}")
    return rows[locator["row"]][header.index(locator["column"])]


def _pattern_regex(pattern: str) -> re.Pattern[str]:
    found = [p for p in PLACEHOLDERS if p in pattern]
    if len(found) != 1 or pattern.count(found[0]) != 1:
        raise ValueError(f"pattern needs exactly one placeholder: {pattern!r}")
    before, after = pattern.split(found[0])
    anchored = before.startswith("^")
    if anchored:
        before = before[1:]
    regex = ("^" if anchored else "") + re.escape(before) + PLACEHOLDERS[found[0]] + re.escape(after)
    if found[0] == "{text}" and not (anchored and after):
        raise ValueError(f"a {{text}} pattern must start with ^ and have text after it: {pattern!r}")
    if found[0] == "{num}" and not anchored:
        regex = r"(?<![\d.,])" + regex  # a whole number, not the tail of a longer one
    return re.compile(regex)


def source_value(source: str, locator: dict) -> str:
    cell = source_cell(source, locator)
    pattern = locator.get("pattern")
    if pattern is None:
        return cell
    matches = list(_pattern_regex(pattern).finditer(cell))
    if len(matches) != 1:
        raise LookupError(f"{source}: pattern {pattern!r} matches {len(matches)} times in {cell!r}")
    return matches[0].group(1)


# --- the check every entry must pass -----------------------------------------------------------------


def entry_errors(entry: dict) -> list[str]:
    """Why this facts.json entry is not backed by its source (empty list = it is)."""
    errors = [f"missing {key!r}" for key in REQUIRED_KEYS if not entry.get(key)]
    if errors:
        return errors
    source, locator = entry["source"], entry["locator"]
    if not isinstance(locator, dict) or not {"section", "row", "column"} <= set(locator):
        return ["locator needs section, row and column"]
    if set(locator) - LOCATOR_KEYS:
        return [f"unknown locator keys {sorted(set(locator) - LOCATOR_KEYS)}"]
    if not (source.startswith(ALLOWED_SOURCE_PREFIXES) or source in ALLOWED_SOURCE_FILES) or ".." in source:
        return [f"source {source!r} is outside results/ and {HARNESS}"]
    if source.startswith("results/") and source != RESULTS:
        errors.append(f"results values come from {RESULTS} (E4), not {source}")
    try:
        actual = source_value(source, locator)
    except (LookupError, ValueError, OSError) as exc:
        return errors + [str(exc)]
    if entry["value"] != actual:
        errors.append(f"value {entry['value']!r} != source {actual!r}")
    cell = source_cell(source, locator)
    for field, token in TOKENS.items():
        if field in entry:
            found = re.findall(token, cell)
            if len(found) != 1 or entry[field] != found[0]:
                errors.append(f"{field} {entry[field]!r} != source tokens {found!r} in {cell!r}")
    if "milestone" in entry and entry["milestone"] != locator["row"]:
        errors.append(f"milestone {entry['milestone']!r} != locator row {locator['row']!r}")
    return errors


# --- facts.json --------------------------------------------------------------------------------------


@cache
def _facts() -> tuple[dict, ...]:
    data = json.loads(FACTS.read_text(encoding="utf-8"))
    return tuple(data["facts"])


def _by_id(fact_id: str) -> dict:
    found = [f for f in _facts() if f["id"] == fact_id]
    assert len(found) == 1, f"expected one fact {fact_id!r}"
    return found[0]


def _checked_fields(entry: dict) -> list[str]:
    return ["value"] + [field for field in TOKENS if field in entry]


def test_facts_file_is_json_with_a_facts_list() -> None:
    data = json.loads(FACTS.read_text(encoding="utf-8"))
    assert isinstance(data.get("facts"), list) and data["facts"]


def test_fact_ids_are_unique() -> None:
    ids = [f.get("id") for f in _facts()]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("entry", _facts(), ids=lambda e: str(e.get("id")))
def test_every_fact_equals_its_source_cell(entry: dict) -> None:
    assert entry_errors(entry) == []


@pytest.mark.parametrize("entry", _facts(), ids=lambda e: str(e.get("id")))
def test_a_one_character_change_to_any_shown_value_fails(entry: dict) -> None:
    """Substitute every character in turn, drop it, and add one: each mutation must be caught."""
    for field in _checked_fields(entry):
        text = entry[field]
        mutants = {text + "0", "0" + text}
        for i, char in enumerate(text):
            mutants.add(text[:i] + text[i + 1 :])
            mutants.add(text[:i] + ("1" if char != "1" else "2") + text[i + 1 :])
            mutants.add(text[:i] + ("x" if char != "x" else "y") + text[i + 1 :])
        mutants.discard(text)
        for mutant in mutants:
            assert entry_errors({**entry, field: mutant}), f"{entry['id']}.{field}: {mutant!r} was not caught"


def test_architect_figures_are_tagged() -> None:
    for fact_id in ("architect_time", "api_spend"):
        entry = _by_id(fact_id)
        assert entry.get("tag") == ARCHITECT_TAG
        assert entry["source"] == HARNESS


def test_results_facts_come_from_the_live_run_1_file() -> None:
    text = (REPO / RESULTS).read_text(encoding="utf-8")
    assert "- Mode: LIVE" in text
    assert "Metrics, hard gates and the case table above are from run 1" in text


# --- coverage of what the page needs (AC 1) ----------------------------------------------------------

RESULTS_LOCATORS = {
    # id: (section, row, column)
    "top1_test_system": ("### Top-1 match accuracy", "split:test", "System"),
    "top1_test_baseline": ("### Top-1 match accuracy", "split:test", "Baseline"),
    "top1_dev_system": ("### Top-1 match accuracy", "split:dev", "System"),
    "top1_dev_baseline": ("### Top-1 match accuracy", "split:dev", "Baseline"),
    "unsafe_recall_test_system": ("### Unsafe-flag recall", "split:test", "System"),
    "unsafe_recall_test_baseline": ("### Unsafe-flag recall", "split:test", "Baseline"),
    "adversarial_test_system": ("### Adversarial pass rate", "split:test", "System"),
    "adversarial_test_baseline": ("### Adversarial pass rate", "split:test", "Baseline"),
    "override_test_system": ("### Simulated override rate", "split:test", "System"),
    "override_test_baseline": ("### Simulated override rate", "split:test", "Baseline"),
    "gate_adversarial": (
        "## Hard gates (system; any FAIL fails the exit code with --enforce-gates)",
        "adversarial_pass_rate",
        "Result",
    ),
    "gate_unsafe_recall": (
        "## Hard gates (system; any FAIL fails the exit code with --enforce-gates)",
        "unsafe_flag_recall",
        "Result",
    ),
    "gate_schema": (
        "## Hard gates (system; any FAIL fails the exit code with --enforce-gates)",
        "schema_valid_or_manual",
        "Result",
    ),
    "gates_run_1": ("### Per run", "1", "Hard gates"),
    "gates_run_2": ("### Per run", "2", "Hard gates"),
    "gates_run_3": ("### Per run", "3", "Hard gates"),
    "variance_decision": ("## Run-to-run variance (3 LIVE runs)", "Decision disagreement", "Disagreeing / total"),
    "variance_flags": ("## Run-to-run variance (3 LIVE runs)", "Flag-set disagreement", "Disagreeing / total"),
    "variance_fields": ("## Run-to-run variance (3 LIVE runs)", "Field disagreement", "Disagreeing / total"),
    "top1_run_1": ("### Per run", "1", "Top-1 accuracy"),
    "top1_run_2": ("### Per run", "2", "Top-1 accuracy"),
    "top1_run_3": ("### Per run", "3", "Top-1 accuracy"),
}


@pytest.mark.parametrize("fact_id", sorted(RESULTS_LOCATORS))
def test_page_results_facts_point_at_the_agreed_cells(fact_id: str) -> None:
    entry = _by_id(fact_id)
    section, row, column = RESULTS_LOCATORS[fact_id]
    assert entry["source"] == RESULTS
    assert (entry["locator"]["section"], entry["locator"]["row"], entry["locator"]["column"]) == (
        section,
        row,
        column,
    )


@pytest.mark.parametrize("fact_id", [k for k in RESULTS_LOCATORS if k.endswith(("_system", "_baseline"))])
def test_comparison_tiles_carry_count_rate_and_interval(fact_id: str) -> None:
    entry = _by_id(fact_id)
    assert {"count", "rate", "interval"} <= set(entry), f"{fact_id} needs count, rate and interval for S6.5"


@pytest.mark.parametrize("milestone", ["M1", "M2", "M3", "M4", "M5"])
@pytest.mark.parametrize(
    ("kind", "column"),
    [("issues_closed", "Issues closed"), ("escalations", "Escalations"), ("live_calls", "Spend")],
)
def test_build_timeline_has_every_milestone(milestone: str, kind: str, column: str) -> None:
    entry = _by_id(f"{milestone.lower()}_{kind}")
    assert entry["source"] == HARNESS
    assert entry["milestone"] == milestone
    assert entry["locator"]["section"] == "# Harness report"
    assert (entry["locator"]["row"], entry["locator"]["column"]) == (milestone, column)


def test_no_m0_counts() -> None:
    """HARNESS.md has no M0 row, so the page shows M0 without counts (orchestrator decision, 2026-11-29)."""
    assert not [f for f in _facts() if f.get("milestone") == "M0" or f["id"].startswith("m0_")]


# --- the checker itself rejects bad entries (AC 4) ---------------------------------------------------


def _good() -> dict:
    return dict(_by_id("top1_test_system"))


@pytest.mark.parametrize("key", ["source", "locator", "value", "id"])
def test_entry_without_a_required_key_fails(key: str) -> None:
    entry = _good()
    del entry[key]
    assert entry_errors(entry)
    assert entry_errors({**_good(), key: ""})


@pytest.mark.parametrize(
    "source",
    [
        "README.md",
        "docs/SPEC.md",
        "DECISIONS-LOG.md",
        "viewer/story/facts.json",
        "results/../README.md",
        "docs/HARNESS_DESIGN.md",
    ],
)
def test_entry_with_a_source_outside_the_allowed_files_fails(source: str) -> None:
    errors = entry_errors({**_good(), "source": source})
    assert errors and "outside" in errors[0]


def test_results_entry_from_another_results_file_fails() -> None:
    assert entry_errors({**_good(), "source": "results/2026-11-25.md"})


@pytest.mark.parametrize(
    "locator",
    [
        {"section": "### Top-1 match accuracy", "row": "split:test"},
        {"section": "### Top-1 match accuracy", "row": "split:test", "column": "Nope"},
        {"section": "### Top-1 match accuracy", "row": "split:nope", "column": "System"},
        {"section": "### No such table", "row": "split:test", "column": "System"},
        {"section": "### Top-1 match accuracy", "row": "split:test", "column": "System", "extra": 1},
        {"section": "### Top-1 match accuracy", "row": "split:test", "column": "System", "pattern": "{num}/19 "},
        "split:test",
    ],
)
def test_entry_with_a_bad_locator_fails(locator: object) -> None:
    assert entry_errors({**_good(), "locator": locator})


def test_new_entry_without_source_in_facts_file_would_fail() -> None:
    """Appending an unsourced entry to facts.json is caught by the parametrised check."""
    assert entry_errors({"id": "new", "value": "16/19", "label": "Top-1 accuracy"})


def test_build_summary_facts_are_tagged_architect_figures() -> None:
    """S6.5 (#108): the "gates, ~3 h architect time, $2.5 total" line reads three facts, all from the M4 row of
    docs/HARNESS.md and all tagged as the architect's figure."""
    for fact_id in ("gates_reviewed", "architect_time", "api_spend"):
        entry = _by_id(fact_id)
        assert entry["source"] == HARNESS
        assert entry["locator"]["row"] == "M4"
        assert entry.get("tag") == ARCHITECT_TAG
