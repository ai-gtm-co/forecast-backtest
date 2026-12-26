# Which ranking earns four review slots?

One fictional queue, three alternative sets of verdicts. In the incomplete case, one selected hit looks promising until we ask what happened to the other five deals. The candidate could finish two hits behind. Keep the queue unchanged.

| Outcome register | Known / eligible | Candidate hits / known selected | Stage hits / known selected | Candidate minus stage, all ties and missing verdicts | Candidate / stage Brier | Review |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [Candidate](../forecast/examples/candidate.json) | 8/8 | 4/4 | 0/4 | +3 to +4 | 0.10875 / 0.5 | Candidate |
| [Baseline](../forecast/examples/baseline.json) | 8/8 | 0/4 | 4/4 | −4 to −3 | 0.55875 / 0.1 | Stage |
| [Uncertain](../forecast/examples/uncertain.json) | 3/8 | 1/2 | 0/1 | −2 to +3 | 0.32417 / 0.38667 | Insufficient |

## Replay the example

Use Python 3.12 and PowerShell from this checkout. The [freeze command](../ranking.py) reads only the [cut](../forecast/examples/ranking.json) and implementation. Keep its SHA-256 receipt independently before opening any labels. The constants below are the original references for these exact fictional files, including LF line endings.

~~~powershell
$out = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))
$cases = 'forecast/examples'
python -I -B -S ranking.py freeze --cut "$cases/ranking.json" --save "$out/blind.json"
$original = '2384a7145e66b0e1e5561d553a9aa932b9071c31314d998b84817111b1042695'
$verdicts = @{
    candidate = '2ef376ce41b9a724fe1256c97d7cfdda286fcc0825e68852bd8efb6def41a0dc'
    baseline = '002b613484507dcc7d322dbe1ccedcf8a9b14dad58a0da335f7e4841c63729c2'
    uncertain = 'ebb43d1b3d8cdaa974d39fbcec72dbe76265d22a7543a434412264f31f93bdd2'
}
foreach ($case in 'candidate','baseline','uncertain') {
    $labelHash = $verdicts[$case]
    python -I -B -S ranking.py score --cut "$cases/ranking.json" --frozen "$out/blind.json" --freeze-sha256 $original --labels "$cases/$case.json" --labels-sha256 $labelHash --save "$out/$case.json"
}
(Get-Content -Raw "$out/uncertain.json" | ConvertFrom-Json).overall
python -I -B -S checks/check_ranking.py
~~~

Use new destinations outside Git. Freeze and REVIEW exit 0. INSUFFICIENT exits 3 with a full report. A changed reference or invalid input exits 2. The [checks](../checks/check_ranking.py) enumerate both queues and every missing verdict for 81 small cases.

## What stays fixed

* One fictional cut contains 1–128 distinct eligible IDs, up to 12 segments and exactly one score row per ID. Both policies spend the same positive number of slots. All clocks use whole seconds in UTC. Effective and observed times must both fall at or before the feature cutoff. Prediction follows or equals the cutoff and precedes the deadline.
* The stage baseline assigns 20%, 40%, 60% and 80% to new, qualified, demo and proposal. Supply candidate percentages as integers from 0 through 100. Each policy orders by descending score then ascending ID. The blind file contains both ranks, cutoff scores, roster, design, source hash and implementation hashes. F and H tie at 65% for the last candidate slot. F wins by ID.
* Each event records a verdict at the common deadline. Its recording time must fall from that deadline through the evaluation time, inclusive. Use one initial won or lost event per observed deal. Later corrections must name the immediately previous event for that deal and advance its recording time. Omission or a final retraction leaves the deal unknown. The uncertain register retains B's original verdict and retraction.
* Replay reconstructs the exact blind bytes before opening verdicts. For another fictional edition, have a separate reviewer retain the original verdict digest for the chosen scenario without seeing either queue. Supply that digest and the independently held freeze receipt. Never regenerate expected hashes from files under review. Hashes cannot establish custody, truthful timestamps, independence or roster completeness. Someone who replaces the trusted references can substitute a different experiment.

## Read the uncertainty

`overall` and `segments` show the same global selections. Segment results count their contribution to the fixed queues without reallocating slots. Population coverage uses known verdicts over eligible deals. Policy coverage uses known selected over selected. Hits count confirmed wins only. A policy's upper hit bound includes every unknown selection.

Brier error averages squared probability error over **all known eligible deals** in the group. Calibration reports mean forecast and observed win fraction in five 20-point bins, left-closed with 100% in the final bin. Empty means and undefined coverage are null. Missing outcomes can bias these descriptive statistics.

* `observed_tie_bounds` varies boundary order independently for each policy and counts only confirmed hits. It is descriptive.
* `missing_bounds` keeps the frozen order and varies unknown outcomes. A shared selection always has one shared outcome.
* `joint_bounds` varies both. For each pair of occupied slot counts, the calculation keeps the lowest and highest possible candidate-minus-stage total. Only boundary ties are interchangeable. Every deal contributes its outcome times the difference in selection indicators. A shared unknown cancels. Only states filling both budgets count.

A policy earns human review only with a strict lead throughout the joint interval and no segment that can favor the other policy. A zero endpoint withholds the choice. Calibration and Brier scores diagnose probability quality separately. No result estimates the effect of reviewing a deal, establishes generalization or authorizes a queue change. These illustrative registers are alternatives for one cut and cannot be pooled.
