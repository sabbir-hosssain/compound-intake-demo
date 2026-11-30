# STATE (rewritten after every issue; one screen max)
Milestone: M6 — explainer page on the Pages site (architect decisions E1–E10, 2026-11-29) · stops at Gate M6: visual review
Active: M6 kickoff (PLAN M6, HARNESS M5 row) → S6.1
Last merges: 17abb19 pages.yml (architect) · #101 M5 viewer · #102 ADR-0004 (architect-approved) · #99 Gate 3 · #98
Blocked (architect): none yet (ADR-0005 will be drafted on S6.1)
Next up: S6.1 move replay + ADR-0005 draft → S6.2 facts.json + test → S6.3 explainer structure
## M6 plan
- `viewer/index.html` becomes the explainer; the replay moves to `viewer/replay.html`; new assets in `viewer/story/`. Every number on the page comes from `viewer/story/facts.json`, checked by `tests/test_story.py`. Same constraints as ADR-0004. No live model calls.
## M5 summary
- **Done on main:** `intake trace` + `viewer/` (#101), ADR-0004 / SPEC §2/§12 / `pages.yml` (#102, architect-approved, from #100). Pages is enabled (source: GitHub Actions) and https://sabbir-hosssain.github.io/compound-intake-demo/ serves the viewer (HTTP 200, checked 2026-11-29).
- **Open from M5 exit:** the README doesn't link the live URL yet; S6.6 adds it (the E9 line and the replay link).
- 915 tests at #101; `ci` green on main; 0 live calls. Metrics: docs/HARNESS.md M5 row.
## M4 summary
- Final results `results/2026-11-26.md` (LIVE run 1 of 3, test split): top-1 16/19 (baseline 11/19); hard gates 10/10 · 10/10 · 64/64 in all 3 runs. v0.1.0 tagged at Gate 3. #91 deferred to v0.1.1.
- Harness metrics and notes: docs/HARNESS.md (M1–M5 rows, M1–M4 notes).
