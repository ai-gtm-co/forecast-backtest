# Can an extra signal keep earning its place?

**Which claim do you want to test?** A probability forecast and a prioritized work queue serve different decisions.

| Decision | Keep fixed | Measure |
| --- | --- | --- |
| Which opportunities earn a review slot? | The historical population, cutoff and manager capacity | [Wins captured at capacity](HISTORY.md) and sensitivity to ties |
| Did the score predict the probability of a win? | Forecast horizon, feature availability and outcome deadline | [Probability protocol](PROTOCOL.md) and the later-cohort results below |

For your own exports, start with the [history file and review design](../docs/bring-your-data.md). Keep the forecast made on the decision date. Recomputing an old score from the latest CRM fields can leak the answer.

## Probability stress test

**Keep the stage forecast.** An evidence flag helped on the selection cohort. It added 70 deals to the likely-wins count on a later test and increased mean squared probability error by 7.08%. This is a synthetic stress test. The [generator](cohorts.py) deliberately reverses the meaning of the flag halfway through the evaluation.

## Reproduce from the repository root

```sh
python -B -m forecast.freeze
python -B -m forecast.evaluate
python -B checks/forecast_sql.py
python -B -m unittest forecast.test_forecast -v
```

Use Python 3.12. The commands require only the standard library. The first refits on 896 training deals and reproduces the [rule](fixed/rule.json) chosen on 336 later selection deals. The second checks the frozen inputs, regenerates the 448 evaluation deals and checks every [prediction](observed/predictions.csv) and [summary](observed/summary.json). Both generation commands accept `--write-new DIRECTORY` to save separate copies to a new directory. The evaluation always reads the frozen rule in this checkout. The third check uses independent SQL against CSVs. It compares the fitted probabilities, chosen weight, nine scores, count thresholds and 45 calibration cells. Bootstrap intervals are reproduced by the Python evaluator.

## What changed?

Compare the [protocol](PROTOCOL.md), [generator](cohorts.py), [frozen inputs](fixed) and [fitted policy](fixed/rule.json) with the [evaluation](evaluate.py). The release contains all stages together. Use a separately dated policy freeze when evaluating your own history. Selection Brier scores were 0.215193 for stage alone, 0.191918 for an equal mixture and 0.182421 for the full conditional forecast. The lowest error fixed the weight at one.

| Later period | Deals | Stage Brier | Selected Brier | Selected minus stage, paired 95% interval | Decision |
|---|---:|---:|---:|---|---|
| First eight weeks | 224 | 0.216502 | 0.167660 | −0.048842 [−0.067312, −0.030892] | Review |
| Last eight weeks | 224 | 0.212426 | 0.291634 | +0.079207 [+0.059981, +0.096999] | Retain stage |
| All sixteen weeks | 448 | 0.214464 | 0.229647 | +0.015183 [+0.000932, +0.029732] | Retain stage |

Lower Brier scores are better. Always predicting zero scores 0.415179 on all 448 deals. Across the entire evaluation, stage includes 145 deals at probability 0.5 or higher. The challenger includes 215, adding 70 and removing none. The protocol requires improvement on the full and late periods. Neither clears that gate.

## Check the probabilities

Each row is a fixed probability band. The final band includes 100%. Entries give count, average forecast and observed win share.

| Band | Stage | With evidence flag |
|---|---|---|
| 0–20% | 152 · 18.2% · 21.1% | 83 · 3.6% · 22.9% |
| 20–40% | 0 · undefined | 150 · 30.0% · 28.7% |
| 40–60% | 151 · 44.4% · 41.1% | 71 · 51.3% · 54.9% |
| 60–80% | 145 · 68.4% · 63.4% | 70 · 61.0% · 45.7% |
| 80–100% | 0 · undefined | 74 · 85.6% · 71.6% |

The strongest warning appears in the lowest flag band. Nineteen of 83 won despite an average forecast near 4%. The flag changed meaning, yet the fitted model kept using the older relationship.

## Counting and limitations

There are 5,040 dated snapshots for 1,680 distinct deals across three chronological blocks. The evaluation has 1,344 snapshots and 448 independent outcomes, with 186 wins, 184 losses and 78 still open at deadline. Those 78 remain in the denominator as zero on-time wins. The 16-day snapshot contains an intentionally revealing field to catch leakage. Tests alter the excluded snapshots and outcomes to check that the 30-day probabilities stay fixed.

The seeds for 3,000 paired deal resamples are 277296 for all weeks, 277297 for the first half and 277298 for the last. This is a fixed, visible experiment with no actual company data. A later forecasting policy needs new evaluation records. No causal, production or past performance claim follows.
