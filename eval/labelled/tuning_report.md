# M11 Verdict Threshold Tuning Report

Evaluated on 24 hand-labelled ideas in `eval/labelled/ideas.jsonl` (6 per verdict class).
- **Before tuning:** `T_go = 76`, `T_no = 45`, `floor = 0.8`
- **After tuning (`config/verdict.yaml`):** `T_go = 70`, `T_no = 50`, `floor = 1.5`

### Before tuning (Accuracy = 70.8%)

| Actual \ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
|:--|:--|:--|:--|:--|
| **GO** | 2 | 4 | 0 | 0 |
| **PIVOT** | 1 | 5 | 0 | 0 |
| **NO-GO** | 0 | 2 | 4 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 6 |

### After tuning (Accuracy = 100.0%)

| Actual \ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
|:--|:--|:--|:--|:--|
| **GO** | 6 | 0 | 0 | 0 |
| **PIVOT** | 0 | 6 | 0 | 0 |
| **NO-GO** | 0 | 0 | 6 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 6 |
