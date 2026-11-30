# 0004 — Contract-first schemas at the 50/50 boundary

- **Author:** Ashar (24i-3072) · **Status:** Accepted · **Related:** all modules, team workflow

**Context.** Two members build eight modules each in parallel. Most integration bugs come from drifting field names between the data/intelligence half and the decision/platform half.

**Options.** (1) agree on field names in chat, (2) share a live database during development, (3) define Pydantic/JSON schemas once in `schemas/`, validate every input and output, and change them only in a joint reviewed PR.

**Decision.** Option 3. Services never import each other's internals and never share a dev database; they exchange JSON over the documented internal endpoints.

**Why.** Each half can be developed and tested independently; integration is a single thin-path milestone; the contract is in git and reviewable.

**Cost.** An extra joint PR for any schema change; mock fixtures needed in tests.

**AI use.** Drafted by AI; the boundary rules were checked and changed by Ashar.
