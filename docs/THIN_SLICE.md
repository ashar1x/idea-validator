# Thin vertical slice (M1 + M3 + M9 + M11 + M13)

Status: **working locally, proven by `scripts/thin_slice_check.py` on 2026-11-30.**
Every number printed by that script comes from the run itself. The knowledge base
and the six dimension scores are **FIXTURE DATA** — synthetic recordings, clearly
flagged in every response (`fixture: true`) and in the UI banner.

```
browser / curl
      |
      v
  gateway :8000          M1  proxy + verdict-card UI
      |
      v
  orchestrator           M3  Validate pipeline, writes one trace record per step
      |
      +--> kb            M6  STUB: reads services/kb/fixtures/evidence.json
      |
      +--> validators    M9  four scorers, reads recorded_scores.json, evidence rule
      |
      +--> verdict       M11 deterministic gates -> weights -> score -> verdict
      |
      +--> agentops      M13 append-only JSONL trace under one run_id
```

## What is real vs fixture

| Piece | Real now? | Honest description |
|:--|:--|:--|
| Verdict engine (M11) | Yes | Gates, weights, confidence, sensitivity, what-if. Pure function, 13 unit tests. |
| Evidence rule (M9) | Yes | A score that cannot cite a retrieved evidence id **abstains**; it is never guessed. |
| Orchestration (M3) | Yes | Real HTTP calls, real step numbering, real trace writes, failures returned as failed runs. |
| Trace store (M13) | Yes | Append-only `traces/<run_id>.jsonl`, read back by `GET /runs/{id}/trace`. |
| Gateway (M1) | Yes | Real proxy and static verdict-card page. Profile/discover forms are stubs. |
| Knowledge base (M6) | **No — FIXTURE** | 4 synthetic evidence items for `idea_lecture_notes`, 1 for `idea_thin_evidence`. |
| Six scores (M10/M9 model calls) | **No — FIXTURE** | Recorded JSON labelled `"model": "fixture-recording@v0"`. |

## Run it

No Docker needed (Docker Desktop was not running when this was verified):

```powershell
python -m pip install -r requirements-dev.txt
python scripts/thin_slice_check.py
```

Expected shape of the output (this is the actual run):

```
[1] idea_lecture_notes (4 fixture sources, inside budget)
    status=succeeded fixture=True run_id=run_fed3ffab9c
    verdict=GO score=75.0 confidence=0.8117 stability=STABLE
    gates={'evidence': 'pass', 'feasibility': 'pass', 'risk': 'pass', 'duplicate': 'pass'}
    trace records=9 (append-only JSONL)

[2] idea_thin_evidence (1 fixture source, must not guess)
    verdict=INSUFFICIENT_EVIDENCE score=51.0 confidence=0.41
    gates={'evidence': 'fail', 'feasibility': 'pass', 'risk': 'pass', 'duplicate': 'pass'}
    reasons=['evidence gate failed: 1 sources / 1 platforms (need 3 / 2)', ...]

[3] gateway serves the verdict-card UI
    GET / -> 10188 bytes of HTML

PASS: thin slice runs end to end (all data labelled FIXTURE)
```

With Docker running:

```powershell
docker compose up --build
# then open http://localhost:8000
```

## How to defend each piece in the viva

**Gateway (M1).** It owns the browser contract and nothing else. `POST /validate` is
forwarded to the orchestrator; the gateway never scores or decides. If the
orchestrator is down it returns `502` instead of inventing a verdict.

**Orchestrator (M3).** It is a state machine with named steps: `intake`, `evidence`,
`scoring`, `verdict`. Each step does one job, checks the HTTP status of the call,
and writes a trace record with a monotonically increasing `step_id`. Because the
steps are explicit, a failed run tells you exactly where it stopped.

**Scorers (M9) and the evidence rule.** Four scorer agents each own a rubric.
The important part is the guard: every returned score must cite an `evidence_id`
that was actually retrieved in this run. Ids are intersected with the retrieved set;
if the intersection is empty, the dimension is recorded as *abstained* with a reason.
That is how the system avoids confident-sounding hallucination.

**Verdict engine (M11).** A pure function: same request and same config produce the
same verdict byte-for-byte (there is a test for that). Order of operations matters
and is deliberate:
1. apply accepted objections,
2. evaluate hard gates (evidence ≥ 3 sources / 2 platforms, feasibility within
   `hours_per_week × weeks × team`, no risk blocker, duplicate escape),
3. weighted score with the goal preset,
4. confidence = `0.7 × mean(confidence) + 0.3 × min(1, sources/5)`,
5. classify, then let gates override:
   - evidence gate fails → `INSUFFICIENT_EVIDENCE`
   - feasibility / risk / duplicate fails → `NO-GO`
   - confidence below 0.5 → `INSUFFICIENT_EVIDENCE`
6. sensitivity: nudge each weight ±10% and the weakest score ±0.5; if any nudge flips
   the verdict, stability is `BORDERLINE`. The verdict still stands; the label just
   warns that it is close to the line.

**Why gates override the score.** A high average must never buy a pass on a hard
constraint. `Project.md` Section 5.2 fixes this order, and the tests assert it.

**AgenticOps (M13).** One JSONL file per run, append-only, one record per agent step
(tool call, decision, LLM call) with latency, model, cost fields and error. The
trace is the audit trail for the report's AgenticOps section, and it is what makes
the "no hidden steps" claim checkable.

## Module ownership in this slice

- Ashar (M1, M3, M9, M11, M13): implemented above.
- Aun (M6): the `services/kb` directory contains a **STUB** that honours the contract.
  Replace `fixtures/evidence.json` reads with hybrid retrieval; keep `SearchResponse`.

## Screenshot checkpoint

No graded screenshot is due from this stage yet. Screenshots 01–02 (branch
protection, PR checks) require the GitHub push. Optional local evidence for your own
notes: run `docker compose up --build`, open `http://localhost:8000`, validate the
first demo idea, and capture the card as `screenshots/ashar/dev-thin-slice.png`
(clearly a dev image, not one of the 22 graded shots).
