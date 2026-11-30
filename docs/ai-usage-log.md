# AI usage log

Template from Guide Section 11.2. Fill one row per significant AI-assisted change. "What you changed" and "Why" must be written by the member, not the tool.

| Date | Tool | What you asked for | What you changed | Why | Member |
|:--|:--|:--|:--|:--|:--|
| 2026-11-30 | OpenCode agent | Read Project.md and Project_Guide.md, design an exact 50/50 split and produce handoff, commit and screenshot plans | Kept the module split at 8/8, reassigned M7 and M12 to the product half for cohesion, rewrote the screenshot split to 11/11 | Split had to be checked against git history; module and screenshot counts had to be exactly even | Ashar |
| 2026-11-30 | OpenCode agent | Draft shared Pydantic schemas and a deterministic verdict engine with unit tests | Added explicit gate ordering, version fields and sensitivity/what-if logic; tightened evidence requirements | Project.md Section 5 requires gates first and no LLM in the verdict | Ashar |
| — | — | — | — | — | Aun |
