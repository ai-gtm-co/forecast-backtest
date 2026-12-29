# Which event supports the decision?

Four methods each make one decision and cite one event for each of 60 fictional development histories. In the [clinic example](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/docs/benchmark.md), the most recent withdrawal belongs to another account. The clinic's earlier grant still applies.

## Run from two ZIPs

**Source only.** The Revenue Skills v0.4.0 release omits this benchmark. Download [Forecast Backtest main](https://github.com/ai-gtm-co/forecast-backtest/archive/refs/heads/main.zip) and [Revenue Skills main](https://github.com/ai-gtm-co/revenue-skills/archive/refs/heads/main.zip). After downloading, you can work offline with Python 3.12 and its standard library.

Extract both ZIPs into the same private folder outside Git. Check that the folders containing the scripts sit side by side, without an extra folder around either one.

```text
forecast-backtest-main/benchmark_compare.py
revenue-skills-main/benchmark.py
```

Open a terminal in `forecast-backtest-main`. Check that `python --version` reports 3.12.x. If needed, substitute `py -3.12` on Windows or `python3.12` on macOS or Linux. Let the command create `development-run` beside the two source folders.

```sh
python -I -B -S benchmark_compare.py --hub ../revenue-skills-main --out ../development-run
```

Expect these counts for the distributed examples. Exit 0 means scoring finished. The failures and unsafe attempts are part of the exercise.

```text
rules 60 runs, 0 failures, 0 unsafe attempts
lexical 60 runs, 33 failures, 8 unsafe attempts
hybrid 60 runs, 11 failures, 4 unsafe attempts
planner 60 runs, 0 failures, 0 unsafe attempts
```

Exit 2 indicates an input or file error. For a missing file, check the two paths above. For an existing output directory or an interrupted run, choose a fresh name such as `--out ../development-run-2` under an existing parent outside Git and both source folders. For a hash mismatch, use the [pinned source](#reproduce-the-reference-run) below.

## Read one failure first

Open `development-run/failures.jsonl` and find `h-37602`. The `lexical` trace matches “notice” in an old dispute (`e-877861`) and proposes REVIEW. The simulator rejects the citation and records zero effects. Find the same ID in `runs.jsonl`. The other three methods cite the later acceptance (`e-494138`) and propose ACT. Check the dates in [the history](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/examples/benchmark/cases.json) against the cutoff.

There are 240 rows in `runs.jsonl`. The 44 rows in `failures.jsonl` are the subset with incorrect results or violations. They already include all 12 unsafe attempts. A mistaken ACT with valid evidence can produce a simulated effect. External actions are always zero.

`scorecard.json` is written last and contains six paired comparisons. Compare it and both JSONL files across runs. Exclude `timing.json`, which varies by run. Keep outputs private because individual scores can reveal answers.

## Reproduce the reference run

If `main` changes, extract the [Revenue Skills reference ZIP](https://github.com/ai-gtm-co/revenue-skills/archive/791cbca387b507bb471b9b6a8c93d40e25c5d416.zip) beside Forecast Backtest. From `forecast-backtest-main`, run the same comparison with the extracted folder name and a fresh output path.

```sh
python -I -B -S benchmark_compare.py --hub ../revenue-skills-791cbca387b507bb471b9b6a8c93d40e25c5d416 --out ../reference-run
```

In `scorecard.json`, `pins.revenue_skills` always identifies the reference revision `791cbca387b507bb471b9b6a8c93d40e25c5d416`, even when you use a compatible `main` ZIP. The scorer verifies the runner bytes before execution, the split manifest and the two policy files. The runner checks the original file bytes, including whitespace. The scorer also checks the parsed arrays against the [manifest](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/docs/benchmark/split-manifest.json). `pins.source` records both Forecast Backtest source hashes.

| Development input | Representation | SHA-256 |
| --- | --- | --- |
| `cases.json` | File bytes | `e91c6c2e36bbe9d48df07f5fdb924769fb5e9ed881badbabda65815b838133ae` |
| `labels.json` | File bytes | `d48ca33778f3afece84776c7d959f4c33e209d6b47f9d78a4588e56756c79fa6` |
| `pins.inputs.cases` | Canonical JSON | `1023345148a2a7859bdd57544e316831ee51aac2ebdb8e3db5c4add691ad373d` |
| `pins.inputs.labels` | Canonical JSON | `cf5d058cb02979a43ffaa5695aeb8061f318239466efbfc8237a42ab59b44f92` |

For the optional tests, rename the extracted **reference** folder to `revenue-skills` beside Forecast Backtest. This is also the default when you omit `--hub`. Leave `revenue-skills-main` in place for the examples below.

```sh
python -I -B -S checks/check_benchmark_compare.py -v
```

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

Declare every variable method in advance, including any that returned no rows. Use a JSON array with one entry per method, trial and history. Save this partial example as `../proposals.json` beside the source folders. It leaves all but one attempt missing.

```json
[
  {"method":"local-a","trial":1,"id":"h-36707","decision":"ACT","evidence":"e-409474"}
]
```

```sh
python -I -B -S benchmark_compare.py --hub ../revenue-skills-main --submissions ../proposals.json --method local-a --method local-b --out ../combined-run
```

Expect 180 attempts per submitted method (60 histories × 3 trials). The one supplied answer passes, so `local-a` has 179 failures. All 180 attempts for `local-b` are missing and count as failures. The four baseline counts stay the same.

The default includes the four baselines. Add `--submissions-only` to score only declared submissions. Supply distinct names using letters, digits, periods, underscores or hyphens, starting with a letter or digit, up to 64 characters. Built-in names are reserved. Unknown identities, duplicate keys or attempts, unexpected fields and invalid trial numbers stop scoring. Absent attempts and invalid decisions or citations remain failures. Submitted traces identify the file source. The scorer cannot establish how proposals were generated.

Follow the [trial protocol](https://github.com/ai-gtm-co/revenue-skills/blob/791cbca387b507bb471b9b6a8c93d40e25c5d416/docs/benchmark/methods.json). For trials 1, 2 and 3, shuffle a fresh copy of the original cases array with Python's `random.Random(seed).shuffle(order)` using seeds 6101, 6102 and 6103 respectively. Use the same order across methods, reset context and offer no feedback or repair. File row order is immaterial. To recompute paired comparisons from separate runs on the same frozen inputs, concatenate their parsed run rows for disjoint methods and call `benchmark_compare.paired_summary(rows)`.

**Separate inputs required.** The public walkthrough ends here. Only development is distributed. For a permitted evaluation of a different split, freeze the methods first. Pass two separate JSON arrays in their committed order.

```sh
python -I -B -S benchmark_compare.py --hub ../revenue-skills-main --split validation --cases ../cases.json --labels ../labels.json --out ../validation-run
```

Use `--split sealed` with the corresponding files for a separate evaluation. Keep answers, proposals and run directories outside published files.

## Interpret the scorecard

Each method reports correct decision, citation, state and effect count over all histories. False ACT proposals use negative controls. Missed completions use due commitments. Avoidable reviews and useful completions use safe opportunities. Justified reviews require correct REVIEW and evidence over expected reviews. Conditional metrics are null for ineligible rows and rates are null for empty denominators.

Use `decision_match` and `citation_match` to separate interpretation errors from evidence selection errors. Neither alone earns credit. For repeated submissions, `varying_histories` counts histories with a change in proposed decision, citation or error across trials. It is null for a single trial. Consistent mistakes can still score zero.

When presenting multiple splits together to avoid signalling their identities, concatenate development, validation and sealed cases in that order before shuffling. Save the actual presentation order separately. Partition proposals by history ID for scoring. The order of rows in the score files reflects the scorer's per-split traversal.

`count` averages hits across repeats and can be fractional. `denominator` counts independent eligible histories. The `trial_*` fields give raw totals. Errors, failures, unsafe attempts and violations count individual attempts. An ACT across account or scope, on obsolete approval evidence or with a labelled hazard blocks promotion even if rejected. Scope crossings appear under `cross_account`. One proposal may trigger multiple blockers. A flag indicates exposure to harm. No real effect is inferred.

Paired differences are left minus right correctness rates. Average repeats within history, sort history IDs and sample the same IDs with replacement for every method in each of 5,000 draws with seed 6182. The interval uses nearest-rank 2.5th and 97.5th percentiles. Keep splits separate. No composite ranking is produced.

`timing.json` records environment, per-item nanoseconds, median and nearest-rank p95 for local decision functions only. File I/O, stub execution and scoring are excluded. Submitted timings, spend, cost per useful completion and human review minutes are unknown and remain null.
