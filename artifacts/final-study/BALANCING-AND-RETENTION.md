# Balancing, retention and the training budget

Round-four effects below are paired within seed. Each estimate is a mean ± sample SD over seeds 15, 16 and 17, in percentage points. Frequencies follow reverse, sort, addition and counting. See the [paired contrasts](summary.json) and [training exposure data](per-seed-round.csv).

## Balanced correct versus pooled correct

| Proposal frequency, current retention | Macro | Worst task |
|---|---:|---:|
| 1:1:1:1 | +0.20 ± 1.41 | +2.34 ± 1.35 |
| 1:1:4:2 | +0.59 ± 1.47 | +1.82 ± 3.16 |
| 1:4:2:1 | −1.37 ± 2.11 | +0.26 ± 2.74 |
| 2:1:1:4 | −2.08 ± 0.79 | −0.52 ± 0.90 |
| 4:2:1:1 | +0.00 ± 1.03 | +1.30 ± 3.69 |

The clearest mean gain in worst-task accuracy was under uniform proposals (+2.34 pp). Under 1:4:2:1, a small worst-task gain came with lower macro accuracy. Under 2:1:1:4, both means fell. A single universal recommendation for balanced sampling would miss these setting-specific tradeoffs.

## Cumulative and replay versus current

Each comparison holds the filtering arm and proposal frequency fixed.

| Frequency | Filtering arm | Retention change | Macro | Worst task |
|---|---|---|---:|---:|
| 1:1:1:1 | Pooled | Cumulative − current | +0.52 ± 1.37 | +3.12 ± 3.12 |
| 1:1:1:1 | Pooled | Replay − current | +0.39 ± 1.41 | +2.60 ± 2.26 |
| 1:1:1:1 | Balanced | Cumulative − current | +1.30 ± 2.43 | +2.86 ± 2.96 |
| 1:1:1:1 | Balanced | Replay − current | +0.98 ± 1.79 | +2.60 ± 2.39 |
| 4:2:1:1 | Pooled | Cumulative − current | −0.20 ± 0.52 | +0.52 ± 2.96 |
| 4:2:1:1 | Pooled | Replay − current | +0.78 ± 0.68 | +3.12 ± 0.78 |
| 4:2:1:1 | Balanced | Cumulative − current | −1.04 ± 0.79 | −0.78 ± 2.07 |
| 4:2:1:1 | Balanced | Replay − current | −0.33 ± 1.77 | −0.52 ± 0.45 |

Under 4:2:1:1, replay increased the mean worst-task accuracy by 3.12 pp for pooled correct and reduced it by 0.52 pp for balanced correct. Replay draws on initial ground-truth answers, so the comparison captures the combined effect of replay and access to those labels. Cumulative retains earlier accepted model outputs.

All 18 round-four trajectories in the 4:2:1:1 comparison used 40 updates and 320 sampled sequences each. Across the six arm-by-retention cells, mean loss-bearing token counts ranged from 995 to 1,016. The sequence budget fixes how many responses contribute to training. Answer lengths and task composition can still change the number and distribution of tokens that receive loss.
