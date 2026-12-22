<h1><picture>
  <source media="(max-width: 600px)" srcset="docs/cover-small.svg">
  <img src="docs/cover.svg" width="1200" alt="Forecast Backtest · Two rankings capture two outcomes each. The unresolved cases can still change the comparison. Fictional example.">
</picture></h1>

[**Start here**](#run-the-staffing-decision) &nbsp; · &nbsp; [Compare two decisions](docs/decision-note.md) &nbsp; · &nbsp; [Use your data](docs/bring-your-data.md) &nbsp; · &nbsp; [Operator guide](docs/operator-guide.md) &nbsp; · &nbsp; [Historical inputs](forecast/HISTORY.md) &nbsp; · &nbsp; [Offline walkthrough](Review.html)

**One weekly review slot. Two competing rankings.** The challenger finds two more eventual winners in the first half. It gives both back in the second. See how the staffing limit and tie order change the decision.

## Run the staffing decision

Extract the whole ZIP or clone the repository. From its root, run the example with Python 3.12. No packages, keys or account needed.

~~~sh
python -I -B -S try_case.py
~~~

The [exercise](try_case.py) checks the expected decision, a failure and its repair. Exit 0 means the checks passed. Add `--json` for the underlying figures.

## When the lead reverses

<picture>
  <source media="(max-width: 640px)" srcset="docs/decision-small.svg">
  <img src="docs/decision.svg" width="940" alt="Running difference in wins selected by the challenger relative to stage. Plus one, plus two, plus one, then zero. Fictional example.">
</picture>

*Fictional data.* [Open Review.html locally to compare three decisions](Review.html) · [Inspect the numbers](docs/result.json)

```sh
python -B -m forecast.capacity --input forecast/examples/history.csv --design forecast/examples/design.json --memo
```

| Four weekly cuts | Baseline | Challenger | Difference |
| --- | ---: | ---: | ---: |
| Early wins selected | 0 | 2 | +2 |
| Later wins selected | 2 | 0 | −2 |
| All wins selected | 2 | 2 | 0 |

**Keep the baseline.** A different order among tied scores could put the challenger one win behind. The range describes selection ambiguity. Reviewing a deal does not prove a rep caused the win.

## Challenge the conclusion

Remove one score row from a private copy of [history.csv](forecast/examples/history.csv). Keep the [independent roster](forecast/examples/design.json) unchanged. The comparison withholds that week and asks for input repair. Restore the missing observation before choosing a ranking. Drop `--memo` for the added, displaced and excluded records.

[Use a different book](forecast/HISTORY.md) with dated scores, a fixed staffing policy and outcomes known by the evaluation date. Without a real historical policy freeze, label the analysis exploratory.

## Look beyond one sample

```sh
python -B -m forecast.capacity --slots 6 --memo
python -I -B -S checks/forecast_sql.py
```

The separate [448-prediction study](forecast/README.md) gives the challenger a nine-win lead followed by an eight-win deficit. Ties can erase the remaining advantage. The SQLite check independently reproduces the probability evaluation. A forecast’s calibration and its usefulness for a staffed queue are different measurements.

[Evaluation protocol](forecast/PROTOCOL.md) · [Inspect the individual scores](forecast/observed/predictions.csv) · [Review the ranking code](forecast/historical.py)

## Review a folder

Both rankings capture two wins. The candidate’s bounded difference is −1 to 0. This is the fictional input for the folder command.

~~~sh
python -I -B -S handoff.py --example
~~~

Expect `HOLD` and exit 3. Keep the baseline. Check unresolved outcomes and later weeks before replacing the ranking.

[Set up your own folder](docs/bring-your-data.md) · [Expected summary](docs/example-decision.json) · [Change one condition](docs/changed-decision.json) · [Command reference](workflow.json)

## In the next review

Compare additional wins per fixed review slot on a later cohort. Report the range under alternate tie orders and the share still awaiting an outcome. Do not attribute causal lift to a replay.

[Compare both results and prepare the owner’s decision note](docs/decision-note.md)

## Scope and feedback

Version 0.3.0. All worked records are fictional. See the [rights notice](LICENSE). This edition adds no project-wide open-source license. Open [Handbook.html](Handbook.html) locally to search the guides. On GitHub, HTML links display source code. Keep operational records outside the checkout. [Safe use and reporting](SECURITY.md) · [Reproduce a discrepancy](CONTRIBUTING.md)

[Type and illustration notices](docs/design/README.md)
