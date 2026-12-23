# Forecast Backtest export templates

Save the raw CSV files under the paths below in a private packet. In a full checkout they are already in `templates/`. The blank files contain headers only. Keep IDs as text, use UTF-8 and ISO dates, and check units before mapping. Examples are fictional.

[Required control files](bring-your-data.md#input-map) · [Review a column mapping](agent-run.md#reuse-an-export-layout)

Supply these companion files from the same review scope where applicable. `design.json`

## history.csv

[Download blank CSV](../templates/history.csv) · [See populated example](../forecast/examples/history.csv)

| Header | Meaning | Example |
| --- | --- | --- |
| `cut` | Forecast cohort date | `2026-09-04` |
| `deal` | Deal reference | `deal-0a` |
| `segment` | Segment key | `north` |
| `latest_input` | Date of the latest evidence used for scoring | `2026-09-02` |
| `scored_at` | Date the scores were frozen | `2026-09-04` |
| `baseline` | Original ranking score | `0.9` |
| `candidate` | Challenger ranking score on the same deal | `0.25` |
| `deadline` | End of the outcome window | `2026-09-18` |
| `outcome` | Recorded outcome under the frozen design | `lost` |
| `recorded` | Date the outcome became observable | `2026-09-19` |
| `tie_order` | Predeclared order for equal scores | `1` |
