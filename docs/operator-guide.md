# Decide whether a forecast deserves a review slot

[Overview](../README.md) · [CSV and policy contract](../forecast/HISTORY.md) · [Frozen evaluation](../forecast/PROTOCOL.md) · [Study results](../forecast/README.md)

**Decision owner** — Sales leadership fixes the review budget. Analytics freezes both ranking policies. A steward verifies who was eligible on each date. Reviewers should agree on the rule for tied scores and the evaluation window before seeing outcomes.

## Read one week before reading the average

In the [11 September rows](../forecast/examples/history.csv), the baseline ranks deal-1a first at 0.90. The candidate ties deal-1b and deal-1c at 0.95. Only one slot is available.

| Rule | Selected | At the fixed deadline |
| --- | --- | --- |
| Baseline | deal-1a | Lost |
| Candidate with recorded tie order | deal-1b | Won |
| Same candidate with the other boundary choice | deal-1c | Lost |

This single choice moves the candidate's gain that week between zero and one. Across the complete four weeks the recorded result is a tie. The most adverse permitted order leaves the challenger one win behind. The result does not estimate the effect of reviewing a deal.

## Build an honest retrospective

Copy [the design](../forecast/examples/design.json) and the input table outside the checkout. Retain one row per eligible deal and cut. Repeated deals in successive weeks represent separate review opportunities. Keep a separate count of unique deals.

1. Fix the baseline actually used, the challenger, available slots, segment policy, horizon and split date. A later design can support an exploratory analysis only.
2. Obtain a separate eligibility roster. Include deals that neither policy selected.
3. Recover the latest input date and score date from the original snapshots. Never reconstruct a prediction using a later stage or outcome.
4. Use the state at the fixed deadline. A still-open deal is a known non-win at the horizon. A missing result remains unknown. Exclude evidence that arrived after the evaluation date.
5. Preserve the original design, command, data digests and policy owner with the decision.

```sh
python -B -m forecast.capacity --input forecast/examples/history.csv --design forecast/examples/design.json
```

Read `weeks` for added and displaced IDs, `excluded_weeks` for incomplete evidence, `cohorts` for the reversal and `by_segment` for uneven behavior. Review time costs and coverage separately.

## Try to break the recommendation

| Change in a disposable copy | Expected result | Remedy |
| --- | --- | --- |
| Delete one eligible score while preserving the roster. | `HOLD` and `REPAIR_INPUTS`. | Recover the missing row and rerun both policies. |
| Use a feature dated after the score. | `INVALID` with a leakage reason. | Use only information available at the original decision. |
| Supply `--slots 2` against the one-slot design. | `FROZEN_BUDGET`. | Run a separately specified sensitivity study without altering the original. |

## Distinguish capture from calibration

The [second exercise](../forecast/README.md) uses 448 fictional predictions. A six-slot comparison asks who would have received review. The Brier score asks how accurate the probabilities were on average. Improved ranking at one staffing level can coexist with worse probability estimates. The synthetic generator deliberately changes the evidence relationship. No external forecast or revenue outcome is being estimated.

> Keep the current policy. At one slot per week, both rankings select two eventual wins. The candidate loses its early lead in the later window and can finish one behind under another tie order. Revisit only after a separately frozen evaluation with complete outcomes.
