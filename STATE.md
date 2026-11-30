# STATE (rewritten after every issue; one screen max)
Milestone: M6 — explainer page · **stopped at Gate M6: visual review** (exit criteria pass on main at c87c139)
Active: none (orchestrator run ended 2026-11-30 ~01:45Z)
Last merges: #115 S6.6 README + docs · #114 S6.5 evidence + build · #113 S6.4 pipeline animation · #112 S6.3 explainer structure · #111 S6.2 facts
Blocked (architect): #104 ADR-0005 draft (issue comment) → architect-approved PR · Gate M6 visual review
Next up: architect visual review → ADR-0005 PR · v0.1.1: #91
## M6 summary
- **State of main (c87c139):** `make viewer` serves the explainer at `/` and the replay at `/replay.html` (both 200; checked by serving `viewer/` in-process); 1144 tests pass; ruff clean; REPLAY `--enforce-gates` passes adversarial 10/10, unsafe recall 10/10, schema 64/64; local redaction check clean (19 terms). Live at https://sabbir-hosssain.github.io/compound-intake-demo/ (Pages deployed each merge).
- **Issues:** 6 (#104–#109 via PRs #110–#115) + kickoff #103. All approved first review: 0 fix rounds. 1 escalation by design (#104 ADR-0005, protected path, E10).
- **What's on the page:** 8 sections; every figure from `viewer/story/facts.json` (40 facts, each re-derived from `results/2026-11-26.md` or `docs/HARNESS.md` by `tests/test_story.py`, with one-character mutation checks); pipeline animation from `traces/clean.json` / `traces/unsafe.json`; `viewer/story/` 68 KB.
- **Deviations:** traces now carry a `pipeline` stage list (`trace_version` 2), via `src/intake/trace.py` + `make traces` (#113); "3 gates" not "three gates" (#114, a word-number would bypass facts.json); M0 shown without counts (no HARNESS row); M5 exit's README link landed in S6.6.
- **Live calls:** 0. Metrics: docs/HARNESS.md M6 row, "M6 notes".
## M5 summary
- `intake trace` + `viewer/` (#101); ADR-0004 / SPEC / `pages.yml` (#102 from #100). Pages enabled by the architect. 0 live calls.
