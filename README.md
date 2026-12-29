<h1><picture>
  <source media="(max-width: 600px)" srcset="docs/cover-small.svg">
  <img src="docs/cover.svg" width="1200" alt="Forecast Backtest · Compare two sales rankings at the same review capacity.">
</picture></h1>

**Test a new deal ranking against the queue your managers could actually review.** Freeze the candidates and scores at each decision date. Give the current policy and challenger the same number of slots.

Run this fictional example from the project root with Python 3.12 and its standard library.

```sh
python -I -B -S handoff.py --example --brief
```

**Expect `HOLD` (exit 3).** The challenger selects two more wins early and two fewer later. Both rankings capture two wins overall. Keep the existing queue. Omit `--brief` for the [full decision](docs/example-decision.json).

For other simulations, [score a shift](docs/shift-score.md), [compare four decision methods](docs/benchmark-compare.md) or [test six review slots per week](#test-six-review-slots-per-week).

**Try with a coding agent**

> Run the example, then help me compare our current ranking with a challenger. Hold review capacity fixed, separate early and late outcomes and flag any inputs unavailable on the ranking date. Tell me what could reverse the recommendation.

[Agent starter](docs/starter.md) · [CSV templates](docs/export-fields.md) · [Map exports and run an agent review](docs/agent-run.md) · [Compare runs](docs/agent-run.md#compare-two-reviews)

[**Use your data**](#use-your-own-data) &nbsp; · &nbsp; [Output JSON](docs/example-decision.json) &nbsp; · &nbsp; [History format](forecast/HISTORY.md) &nbsp; · &nbsp; [Ranking logic](forecast/capacity.py)

| A fair comparison at fixed capacity | What to expect |
| --- | --- |
| **Bring** | One row per eligible deal at each historical cut, both scores, the feature cutoff, outcome availability, tie order and a review design. |
| **Read** | Selected wins, changes in the review queue and the range of possible differences when tied scores change the order. |
| **Forecast owner** | Review the weakest period and the effect of tie order before replacing the baseline. A better historical selection cannot demonstrate causal lift. |

## Start collecting this Friday

Keep the scores you actually had at decision time. [Save a score-only cut](docs/capture.md), then pair it with outcomes once the observation window has elapsed. Run `python -I -B -S checks/capture_history.py` to reproduce four fictional weeks. The check withholds weeks with missing evidence and rejects changes to scores or capacity. A local timestamp cannot prove when a score was made.

For a separate fictional experiment, [compare four review slots under ties and missing outcomes](docs/ranking.md). The three outcome registers are alternatives for one queue. With only three of eight verdicts known, the challenger could finish two wins behind or three ahead. Expect `INSUFFICIENT` (exit 3).

## When the lead reverses

Return to the opening example with one slot per week.

<picture>
  <source media="(max-width: 640px)" srcset="docs/decision-small.svg">
  <img src="docs/decision.svg" width="940" alt="Running difference in wins selected by the challenger relative to stage. Plus one, plus two, plus one, then zero. Fictional example.">
</picture>

[Open Review.html locally to compare three decisions](Review.html) · [Inspect the numbers](docs/result.json)

```sh
python -B -m forecast.capacity --input forecast/examples/history.csv --design forecast/examples/design.json --memo
```

| Four weekly cuts | Baseline | Challenger | Difference |
| --- | ---: | ---: | ---: |
| Early wins selected | 0 | 2 | +2 |
| Later wins selected | 2 | 0 | −2 |
| All wins selected | 2 | 2 | 0 |

The memo reports `KEEP_BASELINE` (exit 0). A different order among tied scores could put the challenger one win behind. Drop `--memo` to inspect added and displaced deals and any excluded weeks. Reviewing a deal does not prove a rep caused the win.

<a name="should-the-challenger-take-the-review-slot"></a>
<a name="challenge-the-conclusion"></a>

## Run the staffing decision

~~~sh
python -I -B -S try_case.py
~~~

The [exercise](try_case.py) removes a score, checks that the replay asks for input repair, then restores the score and confirms the original result. It also checks the [six-slot study](#test-six-review-slots-per-week). Exit 0 means the checks passed. Add `--json` to compare with `observed` in [the saved results](docs/result.json).

To see the effect on the decision, remove the last data row from a practice copy of [history.csv](forecast/examples/history.csv). Leave the [independent roster](forecast/examples/design.json) unchanged. Run the [folder review](#use-your-own-data) again. The decision changes from [HOLD](docs/example-decision.json) to [UNVERIFIED](docs/changed-decision.json) (exit 4). Restore the missing observation before comparing wins.

[Reproduce the change](docs/bring-your-data.md) · [Copy an agent prompt](docs/starter.md) · [See the pipeline route](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/routes.md#pipeline)

## Challenge a forecast with fixed review capacity

**Bring these records.** Weekly deal history and a frozen design with the selection budget, timing and outcome rules. [Field map](docs/bring-your-data.md#input-map) · [Next review](https://github.com/ai-gtm-co/weekly-close)

Use this route for a saved input check and decision. Create `../packets` once in a private folder outside Git. The first command creates a fictional packet. [Preflight](docs/agent-run.md#check-the-packet-before-review) checks its structure. The last command checks that the same files reached the decision.

~~~sh
python -I -B -S agent.py init ../packets/forecast-backtest
python -I -B -S agent.py preflight ../packets/forecast-backtest --save ../forecast-backtest-ready.json
python -I -B -S agent.py run ../packets/forecast-backtest --expect ../forecast-backtest-ready.json --save ../forecast-backtest-decision.json
~~~

Expect `COPIED`, then `READY` (both exit 0), then `HOLD` (exit 3). A structurally valid packet can still lack evidence for replacing the ranking.

For a real review, build a separate packet from one authorized export set. Replace every sample file together and use fresh output names. The required paths inside `forecast-backtest/` are `design.json`, `history.csv`.

<details>
<summary>Open this review in Revenue desk</summary>

This optional view requires the [Revenue Skills installation](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/team.md) in `../revenue-skills`. Find `forecast-backtest.revision` in its [revision list](https://github.com/ai-gtm-co/revenue-skills/blob/main/tools/routes.lock.json). Extract that source archive into a separate folder so the pinned script is at `../tools/forecast-backtest/agent.py`. A different revision or changed files can return `UNVERIFIED` (exit 4). Start from the project root after creating the packet above.

~~~sh
cd ../revenue-skills
python -I -B -S gtm.py workspace ../packets --out ../forecast-backtest-cut
python -I -B -S gtm.py run-all ../forecast-backtest-cut --exports ../packets --only forecast-backtest --tools-dir ../tools --out ../forecast-backtest-checks
python -I -B -S gtm.py dashboard ../forecast-backtest-cut --run ../forecast-backtest-checks --out ../forecast-backtest-desk.html
~~~

Expect `REVIEW` (exit 0) for the workspace, then `HOLD` (exit 3) for both the run and dashboard. Open the local HTML file and select **Reviews** for the finding, next step and reviewer. Keep `forecast-backtest-checks/run.json` with the source cut. The [complete forecast review](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/team.md#forecast) also requires Weekly Close.

</details>

<a name="review-a-folder"></a>

## Use your own data

Start in the project root with an unused sibling path outside Git. The first command creates fictional files (`COPIED`, exit 0). The second reads that folder locally (`HOLD`, exit 3). Add `--brief` to the second command for a short summary.

~~~sh
python -I -B -S handoff.py --init ../forecast-trials-input
python -I -B -S handoff.py --folder ../forecast-trials-input
~~~

Keep the original export read-only. Follow the [input map](docs/bring-your-data.md#input-map) to replace the sample files together for one authorized review. Run only the `--folder` command again. Keep the inputs and results outside Git.

Read `additional_wins_range` (−1 to 0 in the example) beside `early_difference` and `late_difference`. [Use a different book](forecast/HISTORY.md) with dated scores, a fixed staffing policy and outcomes known by the evaluation date. Without a historical policy freeze, label the analysis exploratory.

[Operator guide](docs/operator-guide.md) · [Decision schema](docs/decision.schema.json) · [Save the decision privately](docs/bring-your-data.md#save-the-decision-privately) · [Command reference](workflow.json)

## Look beyond one sample

### Score a simulated shift

```sh
python -I -B -S shift_score.py docs/shift/key.json docs/shift/run.json
```

Expect `"score":100` and `"pass":true` for the fictional Orchid queue. [Lower the budget by one](docs/shift-score.md#can-100-points-still-fail) to see the same score fail. The scorer trusts the recorded events. The [Revenue Skills overnight renewal](docs/shift-score.md#can-i-use-a-revenue-skills-overnight-run) uses the same run format and needs its own scoring key.

### Compare decision methods

**Source only.** [Compare four decision methods](docs/benchmark-compare.md) on 60 fictional development histories using the Forecast Backtest and Revenue Skills `main` ZIPs. Expect 240 attempts and 44 failures, including 12 unsafe attempts. Inspect the rejected citation in `h-37602`. These public cases support debugging only.

### Test six review slots per week

```sh
python -B -m forecast.capacity --slots 6 --memo
python -I -B -S checks/forecast_sql.py
```

The [448-prediction study](forecast/README.md) gives the challenger nine more wins early and eight fewer later. Expect `KEEP_BASELINE` because the overall difference ranges from −29 to +27 under alternate tie orders. SQLite independently reconciles 448 predictions, nine probability scores and 45 calibration bins. It checks probability calculations separately from the queue decision.

[Evaluation protocol](forecast/PROTOCOL.md) · [Inspect the individual scores](forecast/observed/predictions.csv) · [Review the ranking code](forecast/historical.py)

### Other fictional exercises

| Question | Run from the project root | Expected result and limit |
| --- | --- | --- |
| [When does a pilot break even?](docs/pilot-cost.md) | `python -I -B -S pilot_cost.py --volume 240` | Assistance breaks even at 124 cases under the central assumptions. The inputs are estimates. |
| [Can a late correction change a frozen forecast’s score?](checks/check_quarter.py) | `python -I -B -S checks/check_quarter.py` | Three tests pass. One changes the hit count from one to zero without refitting. This is a small test fixture. |
| [Does an approval survive a correction?](docs/challenge.md) | `python -I -B -S challenge.py` | With Revenue Skills and Approval Graph in the linked directory layout, expect 120 eligible authored cases. Variants of a case share evidence. No result authorizes rollout. |

## In the next review

Compare additional wins per fixed review slot on a later cohort. Report the range under alternate tie orders and the share still awaiting an outcome. Do not attribute causal lift to a replay.

[Compare both results and prepare the owner’s decision note](docs/decision-note.md)

If a historical score contains later information, reconstruct the cutoff first. [Hindsight Check](https://github.com/ai-gtm-co/revenue-skills/tree/main/skills/gtm-hindsight-check) is a separate check on the information available then.

## Scope and feedback

Workflow version 0.4.0. All worked records are fictional. [MIT license](LICENSE) · [Scope and exclusions](NOTICE.md). Open [Handbook.html](Handbook.html) locally to search the bundled guides. Use the Markdown links above for the benchmark and shift scorer. On GitHub, HTML links display source code. Keep operational records outside the checkout. [Safe use and reporting](SECURITY.md) · [Reproduce a discrepancy](CONTRIBUTING.md)

[Type and illustration notices](docs/design/README.md)
