# Save predictions before the outcome is known

Use a private folder outside the checkout. Keep one row per eligible deal, including deals that received no review slot. Compare the same population and budget for both methods. Use opaque keys and no free-text notes.

1. Agree on both ranking methods, the split between early and late windows, the outcome horizon and weekly capacity. Use the [design example](../forecast/examples/design.json) as a field reference. Replace its contents, set synthetic to false, and have an independent steward supply the eligible roster for each cut. A new cut can extend the roster. It cannot revise the policy or change who was eligible for earlier cuts.
2. At the decision date in UTC, fill the [score sheet](../templates/scores.csv) without outcomes. Keep the latest input date at or before scoring. Both scores use the same 0–1 scale. Supply the predeclared tie order. Keep a separate saved cut each week.

~~~sh
python -I -B -S capture.py freeze ../private/scores.csv --design ../private/design.json --out ../private/week-1.json
~~~

Keep the returned digest separately in the team's approved records. The local timestamp and hash can expose accidental changes. They cannot establish the integrity of the host clock or prove that someone did not replace an entire record. Historical fictional replays use the synthetic setting. Never present them as prospective trials.

3. After the outcome horizon, supply the [outcome sheet](../templates/outcomes.csv). Record when each result became observable. Open means known to be open at the deadline. Leave absent observations out of the sheet. The join excludes observations arriving after the design's as-of date.
4. Set the evaluation date and include every frozen cut in the independent design roster. Use two or more weeks covering both evaluation windows. The following command illustrates a two-cut roster.

~~~sh
python -I -B -S capture.py assemble ../private/week-1.json ../private/week-2.json --outcomes ../private/outcomes.csv --design ../private/design.json --out ../private/comparison
python -I -B -S agent.py run ../private/comparison
~~~

A missing result holds its cohort rather than scoring the missing row as a loss. An altered score or budget stops the join. Use a different design for a new policy. Review wins captured at the same capacity and inspect the range under ties before replacing a queue.

To reproduce the four-week example entirely offline, run the command below.

~~~sh
python -I -B -S checks/capture_history.py
~~~
