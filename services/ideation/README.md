# M8 — Idea Generator Agents (Aun, 24i-3068)

Runs the bounded multi-agent ideation debate for the Discover workflow:

1. **Ideator (`ideator.py`)**: Proposes ideas fitted to the student's skills, goal, and hours, grounded in M7 gaps and M6 evidence.
2. **Gap Analyst (`gap_analyst.py`)**: Attaches recurring complaints and missing features with `card_id#cN` citations.
3. **Skeptic (`skeptic.py`) + Critic (`M12 /check`)**: Debates up to **3 rounds** (`HARD_MAX_ROUNDS = 3`). Unsupported objections are discarded; ideas defeated by evidence-backed objections are dropped.
4. **Trace (`M13 /trace`)**: Records every step under one `run_id`.
