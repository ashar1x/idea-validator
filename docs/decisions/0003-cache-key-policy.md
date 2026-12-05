# 0003 — Include profile and rubric versions in every cache key

- **Author:** Aun (24i-3068) · **Status:** Accepted · **Related:** M2, M6, M10, M11, M13

**Context.** A verdict depends on the student profile and the rubric/engine versions. Guide Section 12 lists "caching a verdict without the profile and rubric version in the key" as a common mistake: old answers survive a rule change or profile edit.

**Options.** (1) cache by idea id only, (2) cache by idea id + profile id, (3) cache by `profile_id` + `profile_fingerprint` + `rubric_version` + `engine_version` + `idea_hash` (+ TTL, plus active invalidation on `PUT /profile`).

**Decision.** Option 3, implemented in `services/profile/src/cache.py`:
`verdict:{profile_id}:pv{profile_fingerprint}:{rubric_version}:{engine_version}:{idea_hash}`.
Cache hits are exposed in `POST /cache/verdict` (`cache_hit: true`, `cache_key`) and `/metrics`.

**Why.** Any rubric bump (`r5` → `r6`), engine bump, or profile edit produces a new key and invalidates stale `verdict:{user_id}:*` entries immediately (`test_cache_keys_isolate_profiles_and_rubrics_and_expose_hits`).

**Cost.** Lower hit rate immediately after a version bump or profile edit; slightly longer Redis keys.

**AI use.** Drafted with AI assistance; key schema, TTL fallback, and invalidation tests checked by Aun.
