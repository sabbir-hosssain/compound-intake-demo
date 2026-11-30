# STATE (rewritten after every issue; one screen max)
Milestone: M6 — explainer page on the Pages site (architect decisions E1–E10, 2026-11-29) · stops at Gate M6: visual review
Active: S6.4 (#107) merging via #113 → S6.5 (#108)
Last merges: #113 S6.4 pipeline animation · #112 S6.3 explainer structure · #111 S6.2 facts · #110 S6.1 replay → replay.html · #103 M6 kickoff
Blocked (architect): #104 ADR-0005 draft (issue comment) → architect-approved PR
Next up: S6.5 evidence + build (#108) → S6.6 README + docs (#109) → Gate M6 review packet
## M6 plan
- Progress: S6.1 replay at `replay.html` · S6.2 39 sourced facts · S6.3 sections 1–3, 5, 8 · S6.4 section 4 from the traces (traces now carry a `pipeline` stage list, `trace_version` 2, regenerated via `make traces`); 1105 tests. 0 fix rounds so far.
- `viewer/index.html` becomes the explainer; the replay moves to `viewer/replay.html`; new assets in `viewer/story/`. Every number on the page comes from `viewer/story/facts.json`, checked by `tests/test_story.py`. Same constraints as ADR-0004. No live model calls.
## M5 summary
- **Done on main:** `intake trace` + `viewer/` (#101), ADR-0004 / SPEC §2/§12 / `pages.yml` (#102, architect-approved, from #100). Pages is enabled (source: GitHub Actions) and https://sabbir-hosssain.github.io/compound-intake-demo/ serves the viewer (HTTP 200, checked 2026-11-29).
- **Open from M5 exit:** the README doesn't link the live URL yet; S6.6 adds it (the E9 line and the replay link).
- 915 tests at #101; `ci` green on main; 0 live calls. Metrics: docs/HARNESS.md M5 row.
## M4 summary
- Final results `results/2026-11-26.md` (LIVE run 1 of 3, test split): top-1 16/19 (baseline 11/19); hard gates 10/10 · 10/10 · 64/64 in all 3 runs. v0.1.0 tagged at Gate 3. #91 deferred to v0.1.1.
- Harness metrics and notes: docs/HARNESS.md (M1–M5 rows, M1–M4 notes).
