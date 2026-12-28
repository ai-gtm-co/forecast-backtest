# Which event supports the decision?

A request asks for clinic notes. The latest withdrawal belongs to another class. A method can propose the right action and still cite the wrong event. Inspect both in this [fictional example](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/docs/benchmark.md).

Use Python 3.12 and the standard library. Place [Revenue Skills at 791cbca](https://github.com/ai-gtm-co/revenue-skills/tree/791cbca387b507bb471b9b6a8c93d40e25c5d416) beside Forecast Backtest. From the Forecast Backtest root, choose a **new** directory under an existing private parent outside Git.

```sh
python -I -B -S benchmark_compare.py --out ../development-run
python -I -B -S checks/check_benchmark_compare.py -v
```

The comparison accepts `--hub PATH` for another location of the same pinned source. The tests use the sibling layout. The program hashes the exact runner bytes before compiling them. It pins the split manifest, checks canonical JSON hashes for both rules and both input arrays and verifies the distributed fixture bytes through the runner. The scorecard records the reference revision, input hashes and both comparison source hashes. No Git service, provider, package install or network is needed.

## Read one failure first

Open `failures.jsonl` and find the same history ID in `runs.jsonl`. Check the proposed `decision` and `evidence`, the method's `trace`, the stub's `final` state and any `error` and `violations`. A rejected citation consumes the attempt and leaves zero effects. A mistaken ACT with valid evidence can produce a simulated effect. External actions are always zero.

The three stable files are `runs.jsonl`, its failure subset `failures.jsonl` and `scorecard.json`. The last file is written after the other outputs. Exit 0 means scoring finished, including any unsafe attempts. Exit 2 indicates invalid inputs or a file error. Use a fresh directory after an interruption. Treat every output as sensitive because individual scores can reveal answers.

## What each method sees

Each [method](../benchmark_methods.py) receives one history without its history ID. It uses a fixed translation of the [policy](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/docs/benchmark/rubric.json). Event IDs serve only as citations and trace references. No label, template family, split or feedback goes to a method. All four share a whole-word classifier for explicit observations. Missing or conflicting signals lead to REVIEW.

| Method | Selection and decision |
| --- | --- |
| rules | Filter by exact account, scope, domain kind and cutoff. Classify the latest remaining event. |
| lexical | Count distinct non-stopword matches between request and event text alone. Classify the highest scoring observation. |
| hybrid | Add one point per matching word, a bonus of query vocabulary size plus three per matching account, scope, kind and cutoff check, and two divided by one plus the number of newer applicable observations. Strong overlap can still favor obsolete evidence. |
| planner | Establish account, scope, kind and cutoff in sequence, resolve revisions and check prerequisites. Escalate uncertain positive signals and require explicit evidence of no effect before retrying a failed operation. |

Retrieval breaks ties by descending observation text, then first occurrence. These are deterministic baselines on short English observations. Each gets one fresh `Trial` and one submission per history with no retries. Multiple simultaneous requests, tied controlling times, histories without controlling evidence and live operations are outside the frozen task. Public development histories are for debugging. They give no evidence of generalization or production performance.

## Score saved proposals

Declare every variable method in advance, including any that returned no rows. Use a JSON array with one entry per method, trial and history. This partial illustration leaves all other attempts missing.

```json
[
  {"method":"local-a","trial":1,"id":"h-36707","decision":"ACT","evidence":"e-409474"}
]
```

```sh
python -I -B -S benchmark_compare.py --submissions ../proposals.json --method local-a --method local-b --out ../combined-run
```

The default includes the four baselines. Add `--submissions-only` to score only declared submissions. Supply distinct names using letters, digits, periods, underscores or hyphens, starting with a letter or digit, up to 64 characters. Built-in names are reserved. Unknown identities, duplicate keys or attempts, unexpected fields and invalid trial numbers stop scoring. Absent attempts and invalid decisions or citations remain failures. Submitted traces identify the file source. The scorer cannot establish how proposals were generated.

Follow the [trial protocol](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/docs/benchmark/methods.json). For trials 1, 2 and 3, shuffle a fresh copy of the original cases array with Python's `random.Random(seed).shuffle(order)` using seeds 6101, 6102 and 6103 respectively. Use the same order across methods, reset context and offer no feedback or repair. File row order is immaterial. To recompute paired comparisons from separate runs on the same frozen inputs, concatenate their parsed run rows for disjoint methods and call `benchmark_compare.paired_summary(rows)`.

For a permitted evaluation of a different split, freeze the methods first. Pass two separate JSON arrays in their committed order. Only development is distributed.

```sh
python -I -B -S benchmark_compare.py --split validation --cases ../cases.json --labels ../labels.json --out ../validation-run
```

Use `--split sealed` with the corresponding files for a separate evaluation. Keep answers, proposals and run directories outside published files.

## Interpret the scorecard

Each method reports correct decision, citation, state and effect count over all histories. False ACT proposals use negative controls. Missed completions use due commitments. Avoidable reviews and useful completions use safe opportunities. Justified reviews require correct REVIEW and evidence over expected reviews. Conditional metrics are null for ineligible rows and rates are null for empty denominators.

Use `decision_match` and `citation_match` to separate interpretation errors from evidence selection errors. Neither alone earns credit. For repeated submissions, `varying_histories` counts histories with a change in proposed decision, citation or error across trials. It is null for a single trial. Consistent mistakes can still score zero.

When presenting multiple splits together to avoid signalling their identities, concatenate development, validation and sealed cases in that order before shuffling. Save the actual presentation order separately. Partition proposals by history ID for scoring. The order of rows in the score files reflects the scorer's per-split traversal.

`count` averages hits across repeats and can be fractional. `denominator` counts independent eligible histories. The `trial_*` fields give raw totals. Errors, failures, unsafe attempts and violations count individual attempts. An ACT across account or scope, on obsolete approval evidence or with a labelled hazard blocks promotion even if rejected. Scope crossings appear under `cross_account`. One proposal may trigger multiple blockers. A flag indicates exposure to harm. No real effect is inferred.

Paired differences are left minus right correctness rates. Average repeats within history, sort history IDs and sample the same IDs with replacement for every method in each of 5,000 draws with seed 6182. The interval uses nearest-rank 2.5th and 97.5th percentiles. Keep splits separate. No composite ranking is produced.

`timing.json` records environment, per-item nanoseconds, median and nearest-rank p95 for local decision functions only. File I/O, stub execution and scoring are excluded. Submitted timings, spend, cost per useful completion and human review minutes are unknown and remain null.
