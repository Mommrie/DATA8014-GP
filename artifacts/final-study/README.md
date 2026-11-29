# Final study evidence

The frozen study reached 27/27 jobs on 2026-11-14 (core 6/6, frequency rotation 9/9, retention 12/12). The first three jobs ran on Colab A100 and the other 24 on Colab L4. All 27 passed offline checks on the training and test records. The three training seeds were 15, 16 and 17.

- [Results and figure guide](RESULTS.md) and [presentation outline](../../docs/FINAL-PRESENTATION.md).
- [Round-one mechanism figure](round1-mechanism.png) ([PDF](round1-mechanism.pdf), [source data](round1-mechanism.csv)), [paired effects by seed](PAIRED-BY-SEED.md), and [balancing, retention and budget comparisons](BALANCING-AND-RETENTION.md).
- [Generated report](REPORT.md), [all rounds and matched-seed contrasts](summary.json), and [per-seed outcomes and exposure](per-seed-round.csv).
- [Frozen protocol](protocol-lock.json) and [joint verification record](verification.json).
- `curves-*.png` for slides and `curves-*.pdf` for LaTeX. The curves show seed mean and sample SD at each fixed round.

In the original CSV export, `accepted_count` is the accepted count for the **counting task**. For the total, sum `accepted_reverse`, `accepted_sort`, `accepted_add`, and `accepted_count`. Round-one generation is shared across arms within a job; the physical generation totals in `summary.json` count each recorded call once.
