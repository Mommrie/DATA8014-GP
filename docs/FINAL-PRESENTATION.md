# Final presentation outline

## Main sequence

| Slide | Suggested title | Evidence and speaker cue |
|---|---|---|
| 1 | Does correctness filtering amplify task imbalance? | Open with the difference between the tasks proposed, the tasks trained on and the tasks learned. |
| 2 | Why the accepted pool can shift | Draw candidate count × acceptance rate → accepted pool → sampled sequences → loss tokens. Use Table 1's uniform and 4:2:1:1 rows to show opposite changes. |
| 3 | A locked comparison across tasks and seeds | Show one shared initialization and first candidate pool branching to oracle, unfiltered, pooled correct and balanced correct. Mark frozen as round zero. State four rounds, three seeds and 27 verified jobs. |
| 4 | The training mix moves in both directions | Show Table 1 or plot its five rows with zero-based TV axis. Highlight how the loss-token mix can differ from the sequence mix. |
| 5 | Rare-task accuracy improves across four skews | Show the [four rare-task contrasts](../artifacts/final-study/rare-task-contrasts.png) with sample-SD bars. Keep the macro/worst trajectories in backup. Mention that rarity follows the configured frequency. |
| 6 | Retention depends on the setting | Use the main-skew final macro means for current, cumulative and replay. Point out that replay also changes supervision. |
| 7 | What we learned | Filtering can amplify or offset task skew. In this study, pooled filtering improved mean rare-task accuracy versus unfiltered across the tested skews. State the fixed test bank, three seeds and synthetic-task scope. |

## Backup slides and Q&A

- **Why report worst and rare?** The hardest task can receive many candidates. Use the main-skew pooled result to show why both metrics matter.
- **Can the weighted score hide harm?** Give the definition and arm breakdown of the 13 observations relative to frozen. The report preserves the seed and round of each case.
- **Does balanced sampling always help?** Show the matched-seed balanced-minus-pooled results and the retention table. Actual loss tokens can remain skewed under sequence balancing.
- **Did the test set guide training?** Show the frozen protocol and joint verification record. Separate the earlier selection-set pilots from the locked study.

Use the [results and source tables](../artifacts/final-study/RESULTS.md), [uniform trajectory](../artifacts/final-study/curves-q1111-current.png), and [main-skew trajectory](../artifacts/final-study/curves-q4211-current.png). The figures show sample SD across training seeds.
