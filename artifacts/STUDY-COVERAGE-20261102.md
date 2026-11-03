# DATA8014 locked study report

Protocol: `f262510ed3ed6d3b6cfadcaa897ef078af81bb97bd178a6685b7c9a9945414e7`

Completed 3/27 planned jobs; core complete: False.

Missing cells are retained. Mean/sample SD describe training seeds on one fixed question bank; no significance claim.

## Job coverage

| Job | Tier | Status | Infeasible arms |
|---|---|---|---|
| s15-q1111-current | core | not_run | — |
| s15-q4211-current | core | not_run | — |
| s16-q1111-current | core | not_run | — |
| s16-q4211-current | core | complete | — |
| s17-q1111-current | core | not_run | — |
| s17-q4211-current | core | not_run | — |
| s15-q1421-current | rotation | not_run | — |
| s15-q1142-current | rotation | not_run | — |
| s15-q2114-current | rotation | not_run | — |
| s16-q1421-current | rotation | not_run | — |
| s16-q1142-current | rotation | not_run | — |
| s16-q2114-current | rotation | not_run | — |
| s17-q1421-current | rotation | not_run | — |
| s17-q1142-current | rotation | not_run | — |
| s17-q2114-current | rotation | not_run | — |
| s15-q1111-cumulative | retention | complete | — |
| s15-q1111-replay | retention | complete | — |
| s15-q4211-cumulative | retention | not_run | — |
| s15-q4211-replay | retention | not_run | — |
| s16-q1111-cumulative | retention | not_run | — |
| s16-q1111-replay | retention | not_run | — |
| s16-q4211-cumulative | retention | not_run | — |
| s16-q4211-replay | retention | not_run | — |
| s17-q1111-cumulative | retention | not_run | — |
| s17-q1111-replay | retention | not_run | — |
| s17-q4211-cumulative | retention | not_run | — |
| s17-q4211-replay | retention | not_run | — |

## Final-round test outcomes

Percentages; n is observed seeds. Blank SD for n=1.

| Frequency | Retention | Arm | n | Macro mean ± sample SD | Worst mean ± sample SD | Rare mean ± sample SD |
|---|---|---|---:|---|---|---|
| 1:1:1:1 | cumulative | balanced_correct | 1 | 62.89 ± — | 30.47 ± — | — ± — |
| 1:1:1:1 | cumulative | pooled_correct | 1 | 62.70 ± — | 31.25 ± — | — ± — |
| 1:1:1:1 | current | balanced_correct | 0 | — ± — | — ± — | — ± — |
| 1:1:1:1 | current | oracle | 0 | — ± — | — ± — | — ± — |
| 1:1:1:1 | current | pooled_correct | 0 | — ± — | — ± — | — ± — |
| 1:1:1:1 | current | unfiltered | 0 | — ± — | — ± — | — ± — |
| 1:1:1:1 | replay | balanced_correct | 1 | 64.26 ± — | 33.59 ± — | — ± — |
| 1:1:1:1 | replay | pooled_correct | 1 | 64.26 ± — | 32.03 ± — | — ± — |
| 1:1:4:2 | current | balanced_correct | 0 | — ± — | — ± — | — ± — |
| 1:1:4:2 | current | oracle | 0 | — ± — | — ± — | — ± — |
| 1:1:4:2 | current | pooled_correct | 0 | — ± — | — ± — | — ± — |
| 1:1:4:2 | current | unfiltered | 0 | — ± — | — ± — | — ± — |
| 1:4:2:1 | current | balanced_correct | 0 | — ± — | — ± — | — ± — |
| 1:4:2:1 | current | oracle | 0 | — ± — | — ± — | — ± — |
| 1:4:2:1 | current | pooled_correct | 0 | — ± — | — ± — | — ± — |
| 1:4:2:1 | current | unfiltered | 0 | — ± — | — ± — | — ± — |
| 2:1:1:4 | current | balanced_correct | 0 | — ± — | — ± — | — ± — |
| 2:1:1:4 | current | oracle | 0 | — ± — | — ± — | — ± — |
| 2:1:1:4 | current | pooled_correct | 0 | — ± — | — ± — | — ± — |
| 2:1:1:4 | current | unfiltered | 0 | — ± — | — ± — | — ± — |
| 4:2:1:1 | cumulative | balanced_correct | 0 | — ± — | — ± — | — ± — |
| 4:2:1:1 | cumulative | pooled_correct | 0 | — ± — | — ± — | — ± — |
| 4:2:1:1 | current | balanced_correct | 1 | 65.82 ± — | 37.50 ± — | 93.36 ± — |
| 4:2:1:1 | current | oracle | 1 | 65.23 ± — | 34.38 ± — | 92.58 ± — |
| 4:2:1:1 | current | pooled_correct | 1 | 66.60 ± — | 37.50 ± — | 94.14 ± — |
| 4:2:1:1 | current | unfiltered | 1 | 61.13 ± — | 31.25 ± — | 89.06 ± — |
| 4:2:1:1 | replay | balanced_correct | 0 | — ± — | — ± — | — ± — |
| 4:2:1:1 | replay | pooled_correct | 0 | — ± — | — ± — | — ± — |

## Attribution limits

Filtering shares, sampled sequence exposure, and loss-token counts are separate. Oracle adds supervision. Replay uses initial truths. Later-round pools are arm-specific. Rare is undefined under uniform proposals. All prescribed rounds are retained; no best-round selection.

Weighted-up/rare-down cases: 0 seed/arm/round observations; inspect the JSON rather than treating these repeated measurements as independent experiments.
