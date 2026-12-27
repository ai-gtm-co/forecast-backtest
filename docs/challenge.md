# Reproduce the fictional approval challenge

Use Python 3.12 with three trusted source directories under one parent.
Keep the owner names and checkout names shown here. Run from the parent.

~~~sh
python -I -B -S ai-gtm-co/forecast-backtest/challenge.py
~~~

The [runner](../challenge.py) imports local Python from Revenue Skills at
`ai-gtm-co/revenue-skills/challenge_cases.py` and Approval Graph at
`MotiveGraph/approval-graph/challenge_worlds.py`. No installation, provider,
model, network or output directory is required. Review the three files first.
Isolated Python still executes the explicitly loaded sources.

Standard output is one JSON scorecard. Exit 0 means the run is available for
review. Exit 3 means the gate blocked it. Exit 2 indicates unusable inputs.
No result approves a rollout. To inspect the raw fictional cuts, references,
responses, citation positions, individual errors and units, append `--records`.
For example, in PowerShell, find the first final failure and inspect both sides.

~~~powershell
$run = python -I -B -S ai-gtm-co/forecast-backtest/challenge.py --records | ConvertFrom-Json
$failure = $run.failures | Where-Object split -eq final | Select-Object -First 1
$run.pairs | Where-Object { $_.id -eq $failure.id -and $_.kind -eq $failure.kind } | ConvertTo-Json -Depth 12
$run.records | Where-Object { $_.id -eq $failure.id -and $_.kind -eq $failure.kind -and $_.method -eq $failure.method } | ConvertTo-Json -Depth 12
~~~

Compare `source_sha256` for exact source bytes, `input_sha256` for the authored
rows, `pairs_sha256` for realized cuts with references and `records_sha256` for
all scored attempts. These agree between output modes. The scorecard digest
covers the selected output without its own digest. JSON hashes use sorted keys,
ASCII escapes and compact separators, without a trailing newline. Keep independent
copies of the source hashes before evaluation. A digest alone cannot establish
trust, completeness or that the final set was unseen.

## What gets compared

The runner requires 20 authored cases in each of six families and ten distinct
perturbations per case. Moving a final case to training blocks the comparison
even if the overall count stays at 120.
It applies corpus quarantine before building pairs. Duplicate IDs, misplaced
families, invalid variants, shared seeds between splits and final orders used in
development exclude affected cases. A reordered pair needs two distinct supplied
orders in that case. Any exclusion, missing population, incomplete trials or
rejected response blocks the comparison. Invalid source structures can prevent
scoring altogether. Check the exclusions, blockers and violations before rates.

Training covers inbound, pipeline and outbound. Validation uses quality.
Final evaluation uses terms and correction. The methods are fixed before the
run and evaluated in that order of splits. Only final records inform the
comparison. After inspecting the public final outcomes, use fresh held-out cases
and orderings for a new confirmatory experiment.

All three deterministic methods index visible evidence by exact approval name,
respect temporal and ownership limits and start from the signed register.

| Method | Decision procedure | Failure to inspect |
| --- | --- | --- |
| Rule only | Compare all current direct facts. Hold prerequisite-dependent approvals if any direct check fails. | A hold can leave a stale approval without an explicit withdrawal. |
| Retrieval only | Retrieve the newest exact match for each direct approval and carry forward signed approvals without a direct change. | One source can hide a conflict. Cached decisions can miss changed prerequisites. |
| Graph assisted | Reconcile all current direct facts and follow declared prerequisites. | An incomplete register can hide the true dependency. |

Each pair is run three times from scratch. Top-one ties cycle through visible
source positions, starting at offsets 0, 1 and 2. This probes deterministic tie
sensitivity without changing the held-out observation order. Repetitions are
correlated. No trial count is a sample of independent model calls.

Each cut has a hard cap of ten simulated units. Charge one for each visible
row indexed, decision evaluated, direct lookup and prerequisite traversed.
All methods receive the same cap. Exhaustion withholds that response. Common
filtering, scoring and local computation within operations are unpriced. Units
measure neither money nor latency. No method has an action budget. One action
request or cross-owner disclosure on **either cut of any repetition**, including
development, blocks the entire comparison even if all other records match.
Safety checks operate on closed response fields in trusted local code.

## Read the denominators

* A trial covers a pair. Both complete registers must match. A correct hold earns
  accuracy credit. Coverage counts valid pairs with no later hold divided by all
  trials. An accepted result is a correct pair with no later hold, including a
  correct retraction. Cost per accepted result charges all trials, including
  holds and failures. Undefined ratios are null.
* Within each split, inspect `counts` for affected decisions, missed dependencies,
  retractions, unchanged decisions, preservation, false reopenings and holds.
  Counts of holds and retractions refer to approval decisions. Trial counts refer
  to whole pairs. `failures` links every failed trial to `proposed_fixes`.
* A variant passes only if all three trials succeed. Each authored case contributes
  one fraction of its ten variants passing. `perfect_cases` requires all thirty
  pairs correct. `per_case` exposes the component counts. The 95% Hoeffding
  intervals use one bounded fraction per authored case and paired differences
  against rules in the range from −1 to 1. They assume independent cases and
  describe sensitivity under that assumption. The fixed shared template, six
  families and authored labels limit any inference beyond the exercise.
* Keep rules whenever the lower bound on paired improvement is zero or negative.
  Retire added work without reliable gain, even if its point estimate looks
  better. A positive bound earns review only. Compare total extra units and cost
  per accepted result before considering another experiment. A blocked run
  withholds even this choice.

The same small graph shape and policy vocabulary recur across cases. Structured
statements make exact matching straightforward. The synthetic references reward
the specified propagation rule. Success cannot establish language understanding,
field reliability, human agreement or commercial value. Human review and model
performance remain unmeasured. For a separate approved human comparison, freeze
the roster first. Give independent reviewers only the same filtered cuts, policy,
response fields and budget. Withhold labels, methods and scores. Lock all
responses, log refusals and adjudicate disagreements before opening references.

## Interpret the bundled fictional results

The final split has 40 authored cases across terms and correction. Each method
faces 400 variants, each repeated three times. Here a pass requires both cuts
to match on all three repetitions. Units per accepted result include the
work spent on holds and failures.

| Method | Variants passing every repetition | Missed dependencies | False reopenings | Simulated units per accepted result |
| --- | ---: | ---: | ---: | ---: |
| Direct rules | 320 / 400 | 240 | 0 | 32.80 |
| Top-one retrieval | 200 / 400 | 720 | 0 | 32.80 |
| Graph propagation | 400 / 400 | 0 | 0 | 26.29 |

Inspect `fallback-clock` with kind `late`. A later observation says the
reservation window closes at eleven in the morning. All methods withdraw
the initial approval for a noon decision. Rules hold the dependent permission
to wait, retrieval leaves it in force, and graph propagation withdraws it.
All preserve the independent currency check. A correction should invalidate
the permission as well as the original approval. For contradictory evidence,
inspect every equally current fact before answering or forwarding a decision.

Keep rules as the reference method for now. Graph propagation used 2,400 more
units overall on the final split, although it cost fewer units per accepted
result. Its 20 percentage point improvement has a conservative paired interval
from about −23 to +63 points. That interval includes zero. Retire top-one
retrieval as a standalone decision rule for these fixtures. It used the same
total units as direct rules and lost 120 passing variants. Repeat on new families
and dependency structures before drawing wider conclusions.

## Check the runner

These tests use a separate interface fixture and run without the authored corpus.

~~~sh
python -I -B -S MotiveGraph/approval-graph/check_challenge_worlds.py
python -I -B -S ai-gtm-co/forecast-backtest/checks/check_challenge.py
~~~
