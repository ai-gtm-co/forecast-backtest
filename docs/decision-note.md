# Should the challenger take next week’s only review slot?

**Keep the current ranking.** At one slot per week both rankings capture two eventual wins. A lead of two wins in the first window disappears in the second. Tie ordering can leave the challenger one win behind.

## Run the first decision

From the repository root, run these commands one at a time with the [documented runtime](../README.md). They create a new folder of fictional data next to the checkout. Use an empty destination. Leave the first folder unchanged for comparison.

```sh
python -I -B -S handoff.py --init ../forecast-trials-input
python -I -B -S handoff.py --folder ../forecast-trials-input
```

Expect **`HOLD` (exit 3)**. Check the [first decision](example-decision.json) before interpreting a nonzero exit. The program cannot authorize an operational change.

## Change one thing

Create a second copy of the practice data.

```sh
python -I -B -S handoff.py --init ../forecast-trials-second
```

Drop the last row of `history.csv` in a practice copy. Keep the frozen eligible roster and selection budget.

```sh
python -I -B -S handoff.py --folder ../forecast-trials-second
```

Expect **`UNVERIFIED` (exit 4)**. The comparison lacks an eligible observation. A missing score can change who wins the slot. Restore the full population before comparing either ranking. Compare the [second decision](changed-decision.json) with the first. An invalid or unverified input supplies no decision amounts.

## Take it to the owner

**Forecast owner** · Give the forecast owner the eligible roster, dated scores, outcome cutoff and tie rule. Show the result in each time window. Keep unresolved outcomes visible.

Keep this note in the approved internal system. Use a reference to restricted evidence instead of copying rows into the note.

| Record | What the next person needs |
| --- | --- |
| Decision | The request, scope and action still blocked |
| Evidence | Source revision, cutoff with timezone and private reference |
| Accountability | Responsible owner, original deadline and next review time |
| Resolution | Decision, approving person, time and a way to check the result |

## Check the next cycle

Compare additional wins per fixed review slot on a later cohort. Report the range under alternate tie orders and the share still awaiting an outcome. Do not attribute causal lift to a replay.

[Map your data](bring-your-data.md) · [Operating limits](operator-guide.md) · [Return to Forecast Backtest](../README.md)
