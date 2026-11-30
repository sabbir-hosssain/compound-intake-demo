"""S6.3 (#106): the explainer page (viewer/index.html + viewer/story/) keeps the honesty lines, makes no
third-party requests, stores nothing, and stays small and accessible.

URL rule: an absolute URL in an `href` may only point at this repo on GitHub or at its Pages site; no `src`
is ever absolute. Scripts may only fetch same-origin `traces/…` or `story/facts.json`.
"""

import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from test_readme import FORBIDDEN_CLAIMS

REPO = Path(__file__).resolve().parents[1]
VIEWER = REPO / "viewer"
PAGE = VIEWER / "index.html"
STORY = VIEWER / "story"
CREDIT = "Prototyped by Sabbir Hossain with AI coding assistants (Claude) under an architect-defined harness."
SYNTHETIC = "Synthetic data. Fictional, illustrative formulas and limits. Not for clinical use."
ALLOWED_URL_PREFIXES = (
    "https://github.com/sabbir-hosssain/compound-intake-demo",
    "https://sabbir-hosssain.github.io/compound-intake-demo/",
)
PLACEHOLDER_NAMES = {"SH Compounding Network", "TeleHealthSH"}
SIZE_LIMIT = 150 * 1000  # bytes; E7 says < 150 KB, read as the stricter decimal KB
SECTION_IDS = ("hero", "problem", "principle", "pipeline", "model", "evidence", "built", "limits")
ANIMATED_SECTIONS = ("problem", "principle", "pipeline", "evidence", "built")
STORAGE_MARKERS = (
    "localStorage",
    "sessionStorage",
    "indexedDB",
    "document.cookie",
    "XMLHttpRequest",
    "sendBeacon",
    "WebSocket",
    "EventSource",
    "gtag",
    "analytics",
    "api.anthropic",
)


class _Page(HTMLParser):
    """Collects attributes, ids, svg/title nesting and visible text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.attrs: list[tuple[str, str, str]] = []  # (tag, attr, value)
        self.ids: set[str] = set()
        self.svgs: list[bool] = []  # per svg: has a <title> child
        self._svg_depth = 0
        self._skip = 0
        self.text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            self.attrs.append((tag, name, value or ""))
            if name == "id" and value:
                self.ids.add(value)
        if tag == "svg":
            if self._svg_depth == 0:
                self.svgs.append(False)
            self._svg_depth += 1
        elif tag == "title" and self._svg_depth:
            self.svgs[-1] = True
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "svg" and self._svg_depth:
            self._svg_depth -= 1
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.text.append(data)


def _parse(path: Path) -> _Page:
    page = _Page()
    page.feed(path.read_text(encoding="utf-8"))
    return page


@pytest.fixture(scope="module")
def page() -> _Page:
    return _parse(PAGE)


@pytest.fixture(scope="module")
def page_text(page: _Page) -> str:
    return re.sub(r"\s+", " ", "".join(page.text))


def _scripts() -> list[Path]:
    return sorted(STORY.glob("*.js"))


def _honesty_sources() -> list[Path]:
    return [PAGE, *_scripts()]


def _section_html(section_id: str) -> str:
    source = PAGE.read_text(encoding="utf-8")
    match = re.search(rf'<section[^>]*\bid="{section_id}"[^>]*>(.*?)</section>', source, re.DOTALL)
    assert match, f"no section #{section_id}"
    return match.group(1)


def _strip_tags(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


# --- files -------------------------------------------------------------------------------------------


def test_explainer_files_exist() -> None:
    for path in (PAGE, STORY / "story.css", STORY / "story.js"):
        assert path.is_file(), path


def test_story_folder_is_under_the_size_budget() -> None:
    total = sum(p.stat().st_size for p in STORY.rglob("*") if p.is_file())
    assert total < SIZE_LIMIT, f"viewer/story/ is {total} bytes"


def test_page_reuses_the_viewer_tokens_and_loads_story_assets(page: _Page) -> None:
    hrefs = [v for t, a, v in page.attrs if t == "link" and a == "href"]
    srcs = [v for t, a, v in page.attrs if t == "script" and a == "src"]
    assert "styles.css" in hrefs and "story/story.css" in hrefs
    assert srcs == ["story/story.js"]


# --- honesty (E6) ------------------------------------------------------------------------------------


def test_credit_and_synthetic_lines_verbatim(page_text: str) -> None:
    assert CREDIT in page_text
    assert SYNTHETIC in page_text
    assert "non-pharmacist" in page_text


def test_hero_has_the_three_honesty_chips_and_both_buttons() -> None:
    hero = _section_html("hero")
    for chip in ("Synthetic data", "Recorded runs", "Not clinical software"):
        assert f'class="chip">{chip}<' in hero, chip
    assert re.search(r'<a [^>]*href="#how"[^>]*>How it works</a>', hero)
    assert re.search(r'<a [^>]*href="replay.html"[^>]*>Watch a case run</a>', hero)


@pytest.mark.parametrize("path", _honesty_sources(), ids=lambda p: p.name)
def test_every_override_line_says_simulated(path: Path) -> None:
    for line in path.read_text(encoding="utf-8").splitlines():
        if "override" in line.lower():
            assert "simulated" in line.lower(), line


@pytest.mark.parametrize("path", _honesty_sources(), ids=lambda p: p.name)
def test_no_forbidden_claims(path: Path) -> None:
    lowered = path.read_text(encoding="utf-8").lower()
    for phrase in FORBIDDEN_CLAIMS:
        assert phrase not in lowered, phrase


@pytest.mark.parametrize("path", _honesty_sources(), ids=lambda p: p.name)
def test_only_placeholder_organisation_names(path: Path) -> None:
    text = html.unescape(path.read_text(encoding="utf-8"))
    quoted = text if path.suffix == ".html" else ""  # JS string literals are code, not prose
    for name in re.findall(r'["“]([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+)*)["”]', quoted):
        assert name in PLACEHOLDER_NAMES, name
    for name in re.findall(r"\b[A-Z][A-Za-z]*(?:Health|Compounding|Pharmacy|Rx)[A-Za-z]*\b", text):
        assert name in {"TeleHealthSH", "Compounding"}, name


def test_page_writes_no_figures(page_text: str) -> None:
    """E4: every number comes from facts.json (filled in by S6.4/S6.5), none is written into the page."""
    for token in (r"\d+/\d+", r"\d+\s*%", r"\[\d+[–-]\d+\]", r"\$\d", r"~\s*\d"):
        assert not re.search(token, page_text), token


# --- network, storage --------------------------------------------------------------------------------


def test_absolute_urls_only_point_at_the_repo_or_pages(page: _Page) -> None:
    for tag, attr, value in page.attrs:
        if attr == "src":
            assert "://" not in value and not value.startswith("//"), (tag, value)
        if attr == "href" and ("://" in value or value.startswith("//")):
            assert value.startswith(ALLOWED_URL_PREFIXES), value


def test_page_has_no_storage_or_tracking() -> None:
    source = PAGE.read_text(encoding="utf-8")
    for marker in (*STORAGE_MARKERS, "https://fonts.", "<iframe", "@import"):
        assert marker not in source, marker
    assert "<script>" not in source, "no inline scripts"


@pytest.mark.parametrize("path", _scripts(), ids=lambda p: p.name)
def test_scripts_fetch_only_same_origin_traces_and_facts(path: Path) -> None:
    js = path.read_text(encoding="utf-8")
    for marker in (*STORAGE_MARKERS, "http://", "https://", "import(", "importScripts", ".src ="):
        assert marker not in js, marker
    for arg in [part.split(")")[0].strip() for part in js.split("fetch(")[1:]]:
        assert re.fullmatch(r"""(["'`])(traces/[^"'`]*|story/facts\.json)\1""", arg), arg


def test_story_css_loads_nothing_remote() -> None:
    css = (STORY / "story.css").read_text(encoding="utf-8")
    assert "url(" not in css and "@import" not in css and "@font-face" not in css


# --- links -------------------------------------------------------------------------------------------


def test_every_relative_link_resolves(page: _Page) -> None:
    for tag, attr, value in page.attrs:
        if attr not in ("href", "src") or "://" in value or value.startswith(("data:", "mailto:")):
            continue
        if value.startswith("#"):
            assert value[1:] in page.ids, value
            continue
        target = (VIEWER / value.split("#")[0]).resolve()
        assert target.is_relative_to(VIEWER) and target.is_file(), value


def test_limitations_link_the_project_documents(page: _Page) -> None:
    hrefs = {v for _, a, v in page.attrs if a == "href"}
    base = ALLOWED_URL_PREFIXES[0] + "/blob/main/"
    for doc in (
        "README.md",
        "docs/HARNESS.md",
        "docs/DEMO.md",
        "docs/adr/0001-ai-proposes-pharmacist-confirms.md",
        "docs/adr/0002-deterministic-rules-own-safety-flags.md",
        "docs/adr/0003-matching-in-code-not-llm.md",
        "docs/adr/0004-static-replay-viewer.md",
    ):
        assert base + doc in hrefs, doc
        assert (REPO / doc).is_file(), doc
    assert "replay.html" in hrefs


# --- structure and content ---------------------------------------------------------------------------


def test_sections_in_outline_order() -> None:
    source = PAGE.read_text(encoding="utf-8")
    positions = [source.find(f'<section id="{sid}"') for sid in SECTION_IDS]
    assert -1 not in positions, dict(zip(SECTION_IDS, positions, strict=True))
    assert positions == sorted(positions)


@pytest.mark.parametrize("section_id", ANIMATED_SECTIONS)
def test_animated_sections_have_a_text_equivalent(section_id: str) -> None:
    fragment = _section_html(section_id)
    match = re.search(r'class="[^"]*\btext-equiv\b[^"]*"[^>]*>(.*?)</(?:div|ol|ul|p)>', fragment, re.DOTALL)
    assert match and len(_strip_tags(match.group(1))) > 40, section_id


def test_problem_card_is_a_committed_sample_verbatim() -> None:
    match = re.search(r'<pre[^>]*id="rx"[^>]*>(.*?)</pre>', _section_html("problem"), re.DOTALL)
    assert match
    shown = html.unescape(re.sub(r"<[^>]+>", "", match.group(1))).strip()
    assert shown == (REPO / "samples" / "case_004.txt").read_text(encoding="utf-8").strip()
    assert match.group(1).count('class="q"') >= 3


def test_principle_has_one_gate_between_cheap_and_irreversible() -> None:
    fragment = _section_html("principle")
    assert len(re.findall(r'class="gate"', fragment)) == 1
    cheap, gate, hard = (fragment.find(m) for m in ('class="zone cheap"', 'class="gate"', 'class="zone hard"'))
    assert -1 < cheap < gate < hard, "the gate sits between the cheap-to-redo and can't-be-undone zones"
    assert "Cheap to redo" in _strip_tags(fragment[cheap:gate])
    assert "Can't be undone" in _strip_tags(fragment[hard:])


def _readme_table() -> list[str]:
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    section = readme.split("## What the AI does, and what it never does", 1)[1].split("\n## ", 1)[0]
    cells: list[str] = []
    for line in section.splitlines()[3:]:
        if line.startswith("|"):
            cells += [c.strip().replace("`", "") for c in line.strip().strip("|").split("|") if c.strip()]
    return cells


def test_model_section_mirrors_the_readme_table() -> None:
    text = _strip_tags(_section_html("model"))
    cells = _readme_table()
    assert len(cells) == 8
    for cell in cells:
        assert cell in text, cell


def test_every_svg_has_a_title(page: _Page) -> None:
    assert page.svgs, "the page has at least one inline SVG"
    assert all(page.svgs)


def test_reduced_motion_rule_and_visible_focus() -> None:
    css = (STORY / "story.css").read_text(encoding="utf-8")
    assert "@media (prefers-reduced-motion: reduce)" in css
    assert ":focus-visible" in css
    assert "prefers-reduced-motion" in (STORY / "story.js").read_text(encoding="utf-8")


# --- 4 pipeline animation (S6.4) ---------------------------------------------------------------------


def _story_js() -> str:
    return (STORY / "story.js").read_text(encoding="utf-8")


def _fetched(js: str) -> list[str]:
    return [part.split(")")[0].strip().strip("\"'`") for part in js.split("fetch(")[1:]]


def test_pipeline_fetches_the_clean_and_unsafe_traces_and_they_exist() -> None:
    fetched = _fetched(_story_js())
    assert "traces/clean.json" in fetched and "traces/unsafe.json" in fetched
    for rel in fetched:
        assert (VIEWER / rel).is_file(), rel


def test_story_js_hard_codes_no_flag_ids() -> None:
    js = _story_js()
    assert not re.search(r"R\d-\d\d", js), "flag ids come from the trace"
    assert not re.search(r"M-\d\d", js), "flag ids come from the trace"


def test_story_js_hard_codes_no_stage_names_or_order() -> None:
    js = _story_js()
    for name in ("clean.json", "unsafe.json"):
        for stage in json.loads((VIEWER / "traces" / name).read_text(encoding="utf-8"))["pipeline"]:
            assert stage["name"].lower() not in js.lower(), stage["name"]
            assert not re.search(rf"""["'`]{stage["key"]}["'`]""", js), stage["key"]
    # Kinds are read per stage; the only kind written in story.js is the one the dashed arrow starts from.
    assert len(re.findall(r"""["'`](INPUT|CODE|LLM|HUMAN)["'`]""", js)) <= 1, "no list of stage kinds"


def test_confirm_state_is_read_from_the_trace() -> None:
    js = _story_js()
    assert "confirm_blockers" in js and ".pipeline" in js and ".stages" in js


def test_flag_tray_items_are_never_removed() -> None:
    """Flags are only ever added: no code path in story.js removes a single element or list item."""
    js = _story_js()
    for marker in ("removeChild", ".remove(", "replaceChild", "splice(", ".pop(", ".shift(", "outerHTML"):
        assert marker not in js, marker


def test_pipeline_is_scroll_triggered_with_reduced_motion_fallback() -> None:
    js = _story_js()
    assert "IntersectionObserver" in js and "prefers-reduced-motion" in js
    assert "<svg" in js and re.search(r"<title\b", js), "the generated SVG carries a <title>"
    assert 'aria-pressed' in js, "the scenario toggle exposes its state"


def test_pipeline_text_equivalent_names_the_blocked_arrow() -> None:
    text = _strip_tags(_section_html("pipeline"))
    assert "no code path from model output to the record" in text
    assert "CONFIRM" in text and "BLOCK" in text


def test_no_positive_tabindex_and_buttons_are_native(page: _Page) -> None:
    for tag, attr, value in page.attrs:
        if attr == "tabindex":
            assert int(value) <= 0, (tag, value)
        if attr == "onclick":
            raise AssertionError(f"inline handler on <{tag}>")
