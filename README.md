<h1><picture>
  <source media="(max-width: 600px)" srcset="docs/cover-small.svg">
  <img src="docs/cover.svg" width="1200" alt="Forecast Backtest · Compare two sales rankings at the same review capacity.">
</picture></h1>

**Test a new deal ranking against the queue your managers could actually review.** Freeze the candidates and scores at each decision date. Give the current policy and challenger the same number of slots.

```sh
python -I -B -S handoff.py --example --brief
```

**HOLD (3).** The candidate gains two wins in the early window and loses two in the later one. Keep the existing queue until the evidence is stronger. Run locally with Python 3.12.

**Try with a coding agent**

> Run the example, then help me compare our current ranking with a challenger. Hold review capacity fixed, separate early and late outcomes and flag any inputs unavailable on the ranking date. Tell me what could reverse the recommendation.

[Agent starter](docs/starter.md) · [CSV templates](docs/export-fields.md) · [Map exports and run an agent review](docs/agent-run.md) · [Compare runs](docs/agent-run.md#compare-two-reviews)

[**Use your data**](#use-your-own-data) &nbsp; · &nbsp; [Output JSON](docs/example-decision.json) &nbsp; · &nbsp; [History format](forecast/HISTORY.md) &nbsp; · &nbsp; [Ranking logic](forecast/capacity.py)

| A fair comparison at fixed capacity | What to expect |
| --- | --- |
| **Bring** | One deal per historical cut, both scores, the feature cutoff, outcome availability, tie order and a review design. |
| **Read** | Selected wins, changes in the review queue and the range of possible differences when tied scores change the order. |
| **Forecast owner** | Review the weakest period and the effect of tie order before replacing the baseline. A better historical selection cannot demonstrate causal lift. |

Run `python -I -B -S handoff.py --example --brief` for a short decision with the example files. Add `--brief` to your `--folder` command for the same view of a private export. The saved JSON keeps the exact values for reconciliation.

## Start collecting this Friday

Keep the scores you actually had at decision time. [Save a score-only cut](docs/capture.md), then pair it with outcomes once the observation window has elapsed. The comparison uses the original roster, review budget and tie order. Missing evidence stays visible.

For a separate fictional experiment, [compare four review slots under ties and missing outcomes](docs/ranking.md). Replay the same queue with three different outcome registers and inspect calibration by segment.

## When the lead reverses

One fictional slot per week. The challenger selects two more winners early, then gives both back in the later window.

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

**Keep the baseline.** A different order among tied scores could put the challenger one win behind. The range describes selection ambiguity. Reviewing a deal does not prove a rep caused the win.

## Should the challenger take the review slot?

Fictional replay with one change to the input.

| Frozen history | All eligible deals | One deal missing |
| --- | --- | --- |
| Wins captured by baseline | 2 wins | Unknown |
| Wins captured by challenger | 2 wins | Unknown |
| Review | [HOLD](docs/example-decision.json) | [UNVERIFIED](docs/changed-decision.json) |

At one slot a week the early lead reverses in the later window. Keep the current ranking until the full population and tie sensitivity can be checked.

[Reproduce the change](docs/bring-your-data.md) · [Copy an agent prompt](docs/starter.md) · [See the pipeline route](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/routes.md#pipeline)

## Challenge a forecast with fixed review capacity

**Bring these records.** Weekly deal history and a frozen design with the selection budget, timing and outcome rules. [Field map](docs/bring-your-data.md#input-map) · [Next review](https://github.com/ai-gtm-co/weekly-close)

From this checkout, use Python 3.12. Create `../packets` once in a private folder outside Git. The first command creates a fictional packet. [Preflight](docs/agent-run.md#check-the-packet-before-review) checks the inputs. The last command checks that the same files reached the decision.

~~~sh
python -I -B -S agent.py init ../packets/forecast-backtest
python -I -B -S agent.py preflight ../packets/forecast-backtest --save ../forecast-backtest-ready.json
python -I -B -S agent.py run ../packets/forecast-backtest --expect ../forecast-backtest-ready.json --save ../forecast-backtest-decision.json
~~~

**Expected result · `HOLD`.** The challenger gains two wins early and loses two later. Keep the baseline while the later result is unresolved. A business hold exits with code 3.

For a real review, build a separate packet from one authorized export set. Replace every sample file together and use fresh output names. The required paths inside `forecast-backtest/` are `design.json`, `history.csv`.

<details>
<summary>Open this review in Revenue desk</summary>

Use the matching [Revenue Skills installation](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/team.md) alongside this checkout. Start here, then switch into the sibling directory.

~~~sh
cd ../revenue-skills
python -I -B -S gtm.py workspace ../packets --out ../forecast-backtest-cut
python -I -B -S gtm.py run-all ../forecast-backtest-cut --exports ../packets --only forecast-backtest --out ../forecast-backtest-checks
python -I -B -S gtm.py dashboard ../forecast-backtest-cut --run ../forecast-backtest-checks --out ../forecast-backtest-desk.html
~~~

Open the local HTML file and select **Reviews** for the finding, next step and reviewer. Keep `forecast-backtest-checks/run.json` with the source cut. The [complete forecast review](https://github.com/ai-gtm-co/revenue-skills/blob/main/docs/team.md#forecast) requires the other packets too.

</details>

## Use your own data

Use Python 3.12 in the project root. Start in a private workspace with a new sibling folder. The first command creates sample files. The second reads that folder locally.

~~~sh
python -I -B -S handoff.py --init ../forecast-trials-input
python -I -B -S handoff.py --folder ../forecast-trials-input
~~~

Keep the original export read-only. Follow the [input map](docs/bring-your-data.md#input-map) to replace the sample files together for one authorized review. Run only the `--folder` command again. Keep the inputs and results outside Git.

**Read the result.** Read `additional_wins_range` beside `early_difference` and `late_difference`. A tie overall can hide a reversal. Check which deals would have displaced an incumbent selection.

[Operator guide](docs/operator-guide.md) · [Decision schema](docs/decision.schema.json) · [Save the decision privately](docs/bring-your-data.md#save-the-decision-privately)

## Review a folder

The folder command uses fictional inputs for this run. Both rankings capture two wins. The candidate’s bounded difference is −1 to 0.

~~~sh
python -I -B -S handoff.py --example
~~~

Expect `HOLD` and exit 3. Keep the baseline. Check unresolved outcomes and later weeks before replacing the ranking.

[Set up your own folder](docs/bring-your-data.md) · [Expected summary](docs/example-decision.json) · [Change one condition](docs/changed-decision.json) · [Command reference](workflow.json)

## Run the staffing decision

From the project root, use Python 3.12 to run the fictional case locally.

~~~sh
python -I -B -S try_case.py
~~~

The [exercise](try_case.py) checks the expected decision, a failure and its repair. Exit 0 means the checks passed. Add `--json` for the underlying figures.

## Challenge the conclusion

Remove one score row from a private copy of [history.csv](forecast/examples/history.csv). Keep the [independent roster](forecast/examples/design.json) unchanged. The comparison withholds that week and asks for input repair. Restore the missing observation before choosing a ranking. Drop `--memo` for the added, displaced and excluded records.

[Use a different book](forecast/HISTORY.md) with dated scores, a fixed staffing policy and outcomes known by the evaluation date. Without a real historical policy freeze, label the analysis exploratory.

## Look beyond one sample

**Source only.** [Compare four decision methods](docs/benchmark-compare.md) on 60 fictional histories using the Forecast Backtest and Revenue Skills `main` ZIPs. Inspect a rejected citation alongside the event that should have controlled the decision.

[Score a simulated shift](docs/shift-score.md) with four roles and a shared budget. Run `python -I -B -S shift_score.py docs/shift/key.json docs/shift/run.json` for a fictional example. A full score can still fail when a write breaks a safety rule.

```sh
python -B -m forecast.capacity --slots 6 --memo
python -I -B -S checks/forecast_sql.py
```

The separate [448-prediction study](forecast/README.md) gives the challenger a nine-win lead followed by an eight-win deficit. Ties can erase the remaining advantage. The SQLite check independently reproduces the probability evaluation. A forecast’s calibration and its usefulness for a staffed queue are different measurements.

[Evaluation protocol](forecast/PROTOCOL.md) · [Inspect the individual scores](forecast/observed/predictions.csv) · [Review the ranking code](forecast/historical.py)

## In the next review

Compare additional wins per fixed review slot on a later cohort. Report the range under alternate tie orders and the share still awaiting an outcome. Do not attribute causal lift to a replay.

[Compare both results and prepare the owner’s decision note](docs/decision-note.md)

If a historical score contains later information, reconstruct the cutoff first. [Hindsight Check](https://github.com/ai-gtm-co/revenue-skills/tree/main/skills/gtm-hindsight-check) is a separate check on the information available then.

## Scope and feedback

Version 0.4.0. All worked records are fictional. [MIT license](LICENSE) · [Scope and exclusions](NOTICE.md). Open [Handbook.html](Handbook.html) locally to search the guides. On GitHub, HTML links display source code. Keep operational records outside the checkout. [Safe use and reporting](SECURITY.md) · [Reproduce a discrepancy](CONTRIBUTING.md)

[Type and illustration notices](docs/design/README.md)
