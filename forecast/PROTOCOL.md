# Forecast protocol · before evaluation

**Question.** Among deals open 30 days before their scheduled deadline, will a stage model improve when it also uses an evidence flag? The decision is whether to use that signal in an internal probability forecast. No contact or real-world action occurs. This independent synthetic experiment has no historical replay inputs.

## Cohorts and clocks

Each Friday cohort has 28 unique deals. Every deal has a fixed deadline, three snapshots at 44, 30 and 16 days before the deadline, and a single outcome recorded at that deadline. Use calendar days in UTC. Everyone in this generated population is open at the 30-day cut. Keep every one of those deals. Take only the snapshot exactly 30 days before deadline. Exclude the earlier and later snapshots even if their fields seem more informative. An outcome of won counts as 1. Lost or still open at deadline counts as 0. The question is an on-time win. A later win would not alter it. Report open and lost counts separately.

| Use | First forecast | Weeks | Deals | Purpose |
|---|---|---:|---:|---|
| Train | 2024-01-05 | 32 | 896 | Fit stage and evidence rates |
| Select | 2024-10-04 | 12 | 336 | Choose one mixing weight |
| Evaluate | 2025-02-07 | 16 | 448 | Compare fixed forecasts |

All deadlines for one block precede the earliest snapshot of the next. A deal belongs to exactly one block. The 16-week evaluation and two equal eight-week diagnostic periods were chosen in advance. This fixed budget gives 224 independent generated deals per diagnostic period. It has no formal power guarantee. The simulator deliberately changes the meaning of the flag in the second half of the evaluation. This stress condition is known to the designer. Outcomes are uninspected when choosing the policy. The generator is deterministic, with no rerolls.

## Fixed policies

- For each of three stages, estimate the training rate as (wins + 1) / (deals + 2).
- Within a stage and flag, smooth the training rate toward the stage rate with 16 equivalent prior deals. Compare mixtures of 0, 0.5 and 1 times this finer estimate with the balance on the stage rate. Choose the minimum mean Brier score on selection, breaking ties toward the smaller weight. No refitting.
- A probability of at least 0.5 includes a deal in the likely-wins count. Report both directions of change. An all-out policy includes none and assigns zero probability everywhere. It is a reference for this counting decision. No causal effect is estimated.

## Report and reverse

Report mean squared probability error on the identical cohort for both forecasts, as well as the zero reference. Report relative improvement as (baseline minus selected) divided by baseline only for a positive baseline. State raw win, loss and open counts. Use five fixed equal-width calibration bins, left-closed with 1 included in the last, preserving empty bins.

For each window compute the paired change in Brier score, selected minus stage. Resample complete deals within that window, drawing the original number with replacement 3,000 times. Use the stated seed and nearest-rank 2.5th and 97.5th percentiles. These descriptive intervals condition on the fitted rules, observed population and simulator. They exclude selection uncertainty and do not adjust for multiple windows or shared real-world shocks.

A window advances for review only when the upper endpoint is strictly below zero. Require both the complete evaluation and last eight weeks to advance. Otherwise retain the stage baseline. Report a change of verdict between halves in either direction and keep the rule fixed regardless of the result. The visible evaluation becomes reference data after inspection.
