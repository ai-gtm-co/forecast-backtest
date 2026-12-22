# Would the ranking change a staffed review?

Freeze the number of people sales can review before opening the later results. A score can improve on average while sending the desk to fewer eventual winners. This comparison counts wins among the selected opportunities at each cut. Reviewing the same deal in two weeks counts twice.

```sh
python -B -m forecast.capacity --input forecast/examples/history.csv --design forecast/examples/design.json --memo
```

The [small file](examples/history.csv) has three opportunities and one slot at each of four cuts. Activity beats stage by two wins in the early window and loses two in the later window. Overall the recorded order gives a tie. Other resolutions of score ties put the difference between −1 and 0. Keep the baseline. Omit `--memo` to see week-level selections, displaced deals, segment counts and exclusions.

The separate `python -B -m forecast.capacity --slots 6 --memo` example uses 448 synthetic predictions. Its +9 early and −8 late leave +1 overall. Moving ties at the staffing boundary can erase that lead. Do not mix the two example populations.

## Prepare a retrospective

1. Copy [design.json](examples/design.json) and [history.csv](examples/history.csv) into a private working folder. Record the baseline actually used, challenger, population, steward, source and fixed horizon. Use `synthetic: false` only for an authorized local study.
2. Recover the dated rule freeze, tie policy, staffing and later-window start from records that predate evaluation. Do not invent a historical freeze. If none exists, label the exercise exploratory and establish a prospective holdout.
3. Obtain a complete expected deal roster for each cut from a separate steward record. Use the same opaque deal and segment identifiers across files. Include the full eligible population, even if neither method picked a deal.
4. Set `as_of` to the evaluation date. Use one consistent end-of-day boundary. Intraday feeds need an upstream snapshot proving information was available at the decision time. Preserve the source and file digests privately.

| CSV field | Required evidence |
|---|---|
| `cut,deal,segment` | One row per dated review opportunity and deal |
| `latest_input,scored_at` | Latest information available to either method, then scoring date. Neither may be later than the cut. |
| `baseline,candidate` | Probabilities from 0 to 1 as plain decimals, up to 18 fractional places |
| `deadline` | Cut plus the frozen 1–730 calendar days |
| `outcome,recorded` | State at the deadline, recorded on or after it. Use `won`, `lost` or `open`. Leave both blank when unknown. |
| `tie_order` | Whole number. Unique within each cut for `logged-order`. With `stable-id` the deal ID breaks ties. |

All dates use `YYYY-MM-DD`. Rank higher scores first, using the frozen order for equal scores. A known open opportunity at the horizon counts as no on-time win. A missing result is unknown. Future information in an input invalidates the run. Missing roster members, immature cuts and outcomes unavailable as of evaluation withhold the affected cut. Resolve the source discrepancy and rerun before using a winner.

## Read the limits

Inspect both periods, the deals displaced, staffing, the eligibility counts and the range under alternative tie orders. The range bounds selection ambiguity. It is not a confidence interval. A calibration statistic and the number of winners selected answer different questions. A change in observed selection says nothing about what a rep would have caused by reviewing a deal. Keep costs, contact limits and fairness review separate. No policy changes automatically.
