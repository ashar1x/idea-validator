# 0008 — Treat all fetched web/API text as untrusted data at M5

- **Author:** Aun (24i-3068) · **Status:** Accepted · **Related:** M4, M5, M12

**Context.** Scouts (M4) pull public posts and repository descriptions from Hacker News, GitHub, and Reddit. External text can contain prompt-injection strings (`<system>`, `ignore previous instructions`, API-key exfiltration directives) or target private/disallowed hosts.

**Options.** (1) let each scout fetch directly and rely solely on M12 downstream, (2) route every external fetch through M5 `POST /fetch` with allow-list + `robots.txt` + rate limits + instruction sanitisation (`is_data=True`), (3) drop entire documents on any suspicious match.

**Decision.** Option 2 (`services/tools/src/`). M5 is the single internet egress pod (`app=tool-layer` in `k8s/networkpolicy.yaml`). Every response scrubs injection spans with `[removed: possible prompt injection]` while preserving legitimate product feedback, logs match flags, and sets `is_data=True` and `sanitized=True`.

**Why.** Defence in depth: M4 cannot bypass allow-list/robots/rate limits, and poisoned text is neutralised before ingestion into M6 while keeping valid pain quotes intact (`test_rate_limit_cache_and_poisoned_page_sanitisation`).

**Cost.** One extra intra-cluster HTTP hop per upstream request (mitigated by M5's URL TTL cache).

**AI use.** Drafted with AI assistance; allow-list domains, regex patterns, and isolation tests verified by Aun.
