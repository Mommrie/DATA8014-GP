# Results for the report and presentation

Correctness filtering changed the mix of training tasks in both directions. In round one, pooled filtering increased imbalance in the uniform condition and two skewed rotations, and reduced it in the other two skewed conditions. At round four, pooled filtering improved the mean accuracy of the low-frequency tasks relative to unfiltered self-training in all four skewed conditions.

The frozen study used Qwen2.5-0.5B with LoRA on reverse, sort, addition and counting. Each run had four rounds, 512 candidates and 40 updates per round for each updated arm, with learning rate 5e-5 and effective batch size 8. Arms within a job shared their initial model and first-round candidates. Later candidates came from each arm's updated model. Evaluation used a fixed 512-question test bank after the protocol was locked. See the [study design](../../docs/STUDY.md) and [verification record](verification.json).

## Table 1. How the training mix changed in round one

Each entry is the mean total variation distance to a uniform task mix across seeds 15, 16 and 17. The proposal column is the configured distribution. The other columns use the observed shares for pooled correct, normalized separately at each stage. Total variation is half the sum of the four absolute share differences.

| Frequency (reverse:sort:add:count) | Proposal | Accepted | Sampled sequences | Loss tokens |
|---|---:|---:|---:|---:|
| 1:1:1:1 | 0.000 | 0.225 | 0.218 | 0.261 |
| 1:1:4:2 | 0.250 | 0.384 | 0.375 | 0.473 |
| 1:4:2:1 | 0.250 | 0.235 | 0.231 | 0.320 |
| 2:1:1:4 | 0.250 | 0.394 | 0.396 | 0.293 |
| 4:2:1:1 | 0.250 | 0.077 | 0.074 | 0.157 |

For the mechanism paragraph, the accepted count for a task equals its candidate count times its acceptance rate. Starting from uniform proposals, uneven acceptance makes the pool skewed. Starting from skewed proposals, higher acceptance for less frequently proposed tasks can offset the imbalance. Sequence sampling and answer lengths further change the exposure that enters the loss. See the [per-seed CSV](per-seed-round.csv).

**Figure caption.** Proposal shares, within-task acceptance rates and accepted-pool shares in round one. Bars are equal-weight means across the three seeds. Under uniform proposals, reverse fell from 25.0% of candidates to 11.8% of the accepted pool while addition rose to 37.7%. Under 4:2:1:1, reverse fell from 50.0% to 32.3%, bringing the mix closer to uniform. [PNG](round1-mechanism.png) · [PDF](round1-mechanism.pdf) · [source counts](round1-mechanism.csv)

## Table 2. Round-four pooled correct minus unfiltered

Current-round retention. Entries are mean ± sample SD of within-seed differences, in percentage points, for three training seeds. Rare means the tasks assigned the minimum proposal frequency, and is undefined under uniform proposals.

| Frequency | Macro | Worst task | Rare tasks |
|---|---:|---:|---:|
| 1:1:1:1 | +5.08 ± 0.20 | +4.95 ± 2.39 | — |
| 1:1:4:2 | +6.05 ± 1.74 | +5.73 ± 2.96 | +7.16 ± 2.60 |
| 1:4:2:1 | +7.36 ± 0.98 | +5.99 ± 5.86 | +5.99 ± 2.39 |
| 2:1:1:4 | +5.99 ± 3.03 | +3.91 ± 5.12 | +6.90 ± 3.32 |
| 4:2:1:1 | +6.71 ± 1.08 | +6.77 ± 3.93 | +5.34 ± 4.30 |

Use the [uniform curves](curves-q1111-current.pdf) and [main-skew curves](curves-q4211-current.pdf) for the full trajectory. The [rare-task comparison](rare-task-contrasts.pdf) visualizes the four paired contrasts. The main skew illustrates why the rare and worst metrics answer different questions: pooled correct reached 91.54% on rare tasks and 31.51% on the worst task.

Rare-task differences were positive in all 12 seed-by-skew comparisons. The worst-task contrasts included a tie and a decline. Rotations share the same three training seeds and test bank, so the 12 comparisons describe consistency across settings. [Paired effects by seed](PAIRED-BY-SEED.md)

## Retention and aggregate tradeoffs

In the main skew, pooled correct reached 63.80%, 63.61% and 64.58% final macro accuracy with current, cumulative and replay respectively. Balanced correct reached 63.80%, 62.76% and 63.48%. Report variation and paired comparisons from [summary.json](summary.json). Replay includes initial ground-truth labels, so the comparison combines retention and a change in supervision. The study aligns update and sequence budgets and records actual loss tokens.

See the [balancing and retention analysis](BALANCING-AND-RETENTION.md) for matched-seed effects on macro and worst-task accuracy, plus a concrete comparison of sequence and token budgets.

There were 13 seed/arm/round observations with higher deployment-weighted accuracy and lower rare-task accuracy relative to the same-seed frozen model: six unfiltered, three oracle, three balanced correct and one pooled correct. These are repeated observations inside the study, and they support reporting both metrics. They do not establish a general decline caused by filtering.

The three seeds quantify training variability on one fixed test bank. The study covers four synthetic tasks with exact final-answer verification and a single small model. Effects can differ under different models, verifiers and task mixes. Oracle supplies correct supervision, while pooled versus unfiltered compares complete self-training policies that differ in label quality and task composition.
