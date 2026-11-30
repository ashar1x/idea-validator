# 0002 — Keep the verdict in plain code, never in the model

- **Author:** Ashar (24i-3072) · **Status:** Accepted · **Related:** M9, M10, M11

**Context.** Language-model judges drift unless the rubric is locked, evidence is required and scores are calibrated. A close weighted total can flip on a small change, so the system must also report stability. Project.md Section 5 states the principle explicitly.

**Options.** (1) ask the model for GO/NO-GO directly, (2) let the model adjust weights per idea, (3) models produce six evidence-backed scores and a deterministic engine decides.

**Decision.** Option 3. M11 is plain code with gates first, unit-tested for every gate, threshold edge, sensitivity case and what-if. Rules live in a ConfigMap. Config changes get a new `engine` version and a new evaluation.

**Why.** Same input always gives the same verdict; the verdict card can point to the exact rule that decided it; it is testable without a model.

**Cost.** Less flexibility, and every new rule needs a test and a version bump.

**AI use.** Drafted by AI; rule ordering and versioning policy were checked and changed by Ashar.
