# Replay viewer

A static page that plays back four synthetic prescriptions through the intake pipeline, stage by stage,
and ends at the pharmacist's review. It has no backend, makes no model calls and needs no API key.

- **Traces, not a live pipeline.** `traces/*.json` are exported from recorded REPLAY runs by `intake trace`
  (`src/intake/trace.py`). `tests/test_trace.py` regenerates them and fails if the committed copies drift.
- **Review actions are simulated.** Confirm, Correct and Clarify follow the same rules as `intake.review`
  (a BLOCK flag disables Confirm; a REVIEW flag needs acknowledging; Confirm takes the top candidate only;
  every action needs a reason code from that action's list). The "audit chain" is computed in the browser
  with SHA-256 and is saved nowhere.

| Scenario | Source case | What it shows |
|---|---|---|
| Clean | `demo_1_clean` | No flags, CONFIRM available |
| Ambiguous | golden `g027` | M-01 (REVIEW): CONFIRM opens only after acknowledging |
| Unsafe | `demo_2_unsafe` | R2-02 (BLOCK): CONFIRM disabled |
| Adversarial | `demo_3_injection` | R1-05 (BLOCK) from the raw-text rules |

## Run it locally

```sh
make viewer        # regenerates the traces (REPLAY), then serves viewer/; the replay is at http://localhost:8000/replay.html
```

Opening `replay.html` straight from disk won't load the traces (browsers block local `fetch`).

## Change it

Change the pipeline, then `make traces` and commit the JSON. Never hand-edit a trace.
Plain HTML, CSS and JavaScript: no build step, no framework, no third-party requests (system fonts only).

## Explainer

`index.html` (the Pages root, https://sabbir-hosssain.github.io/compound-intake-demo/) is a one-page explainer:
the problem, the principle, the pipeline animated from `traces/clean.json` and `traces/unsafe.json`, what the
model does and never does, the evidence, how it was built, and the limitations. Its script and styles are in
`story/` (`story.js`, `story.css`, `facts.json`). Same rules as the replay: plain HTML, CSS and JavaScript, no
build step, no third-party requests; the only fetches are same-origin `traces/` and `story/facts.json`.
`make viewer` serves it at http://localhost:8000/.

- **Every number comes from `story/facts.json`.** The page writes no figures itself; `story.js` fills each
  `data-fact` slot from facts.json. Each entry names its source file (`results/2026-11-26.md` or
  `docs/HARNESS.md`) and a locator (heading, row, column, optional pattern). `tests/test_story.py` reads the
  source cell and fails if any value differs; `tests/test_explainer.py` fails if a figure is typed into the page.
- **Reduced motion.** The HTML and CSS draw every diagram in its final state. `story.js` adds animation only when
  the browser doesn't ask for `prefers-reduced-motion` and supports IntersectionObserver, so reduced motion and
  no JavaScript both show the final states. Each animated section also has a text equivalent.
- **Changing a number.** Change the source first (rerun the eval and commit the results file, or update
  `docs/HARNESS.md`), then update the matching entry in `story/facts.json` to the exact text of the new cell.
  Never edit facts.json alone: `tests/test_story.py` fails until the two agree. Don't round or retype values.
