# 0003 — Include profile and rubric versions in every cache key

- **Author:** Aun (24i-3068) · **Status:** Accepted · **Related:** M2, M6, M10, M11, M13

**Context.** A verdict depends on the student profile and the rubric/engine versions. Guide Section 12 lists "caching a verdict without the profile and rubric version in the key" as a common mistake: old answers survive a rule change.

**Options.** (1) cache by idea id only, (2) cache by idea id + profile id, (3) cache by idea id + profile id + rubric version + engine version (+ TTL).

**Decision.** Option 3, with a TTL. Cache hits are exposed in the trace record (`cache_hit: true`) and on the dashboard.

**Why.** A rule change produces a new version and therefore a new key; stale verdicts cannot leak across students or rubric versions.

**Cost.** Lower hit rate immediately after a version bump; slightly longer keys.

**AI use.** Drafted by AI; the key fields and TTL policy were checked and changed by Aun.
