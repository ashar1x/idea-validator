# M2 — Profile, Session and Cache (Aun, 24i-3068)

Layered backend following `routes -> services -> repositories` with SQLAlchemy ORM,
Alembic migrations, and a version-aware Redis cache (with in-memory TTL fallback).

## Cache-key policy (ADR 0003)

Verdict cache keys always include `profile_id`, `profile_fingerprint`, `rubric_version`,
`engine_version`, and `idea_hash`:

```text
verdict:{profile_id}:pv{profile_fingerprint}:{rubric_version}:{engine_version}:{idea_hash}
```

Updating a profile via `PUT /profile` immediately invalidates cached keys under
`verdict:{profile_id}:*` and `retrieval:{profile_id}:*`.

## Commands

```bash
alembic -c services/profile/alembic.ini upgrade head
pytest services/profile -q
```
