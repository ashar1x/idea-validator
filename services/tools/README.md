# M5 Tool Layer & M4 Scout Agents (Aun, 24i-3068)

- **M5 (`services/tools`)** is the single controlled exit to the internet (`app=tool-layer` in Kubernetes `NetworkPolicy`):
  - Enforces a strict domain allow-list and rejects loopback/private IP targets.
  - Checks `robots.txt` per origin, sends a clear `User-Agent`, enforces per-domain rate limits, and caches responses.
  - Strips prompt-injection directives (`<system>`, `ignore previous instructions`, exfiltration patterns) and always sets `is_data=True`.
- **M4 (`services/scouts`)** collects public items from Hacker News (Firebase API), GitHub (REST API), and Reddit (official JSON API) **exclusively** through M5 `POST /fetch`, isolating per-source failures so one outage never kills a run.
