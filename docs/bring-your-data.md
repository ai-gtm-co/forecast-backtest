# Bring your own data

[Overview](../README.md) · [Operator guide](operator-guide.md) · [Workflow contract](../workflow.json) · [Decision schema](decision.schema.json)

**Forecast owner** · Decide whether the candidate ranking earns a replacement review under a fixed budget.

[Map the files](#input-map) · [Read the decision](#what-to-take-to-the-meeting) · [Run the supplied case](#reproduce-the-supplied-decision)

## Set up a separate folder

Use Python 3.12 from the root of a complete copy. The commands use the standard library. No service or package installation is required.

Run both lines once unchanged to practice. The first creates a new sibling folder containing fictional inputs. The second reads that folder and returns the same decision in supplied mode. A copied example is still fictional.

~~~sh
python -I -B -S handoff.py --init ../forecast-trials-input
python -I -B -S handoff.py --folder ../forecast-trials-input
~~~

Work in an approved private location. Keep originals read-only. Collect one complete, authorized cut and replace the examples together. Use opaque IDs wherever the contract permits. Keep credentials and unrelated records out.

## Input map

| File relative to the new folder | Example in this project |
| --- | --- |
| `history.csv` | [forecast/examples/history.csv](../forecast/examples/history.csv) |
| `design.json` | [forecast/examples/design.json](../forecast/examples/design.json) |

Freeze the design before scoring. This wrapper applies a conservative replacement rule. The overall lower bound must be positive, and both periods must exist with nonnegative lower bounds. The underlying analysis can be complete while the replacement decision remains on hold.

**Change one thing in a practice copy.** Keep the frozen design and remove one eligible row from the practice history. The comparison can no longer establish full coverage.

[See the changed decision](changed-decision.json) · Expected state `UNVERIFIED`.

## What to take to the meeting

**Forecast owner** — Read `additional_wins_range` beside `early_difference` and `late_difference`. A tie overall can hide a reversal. Check which deals would have displaced an incumbent selection.

Inspect the lower bound and later weeks. Record whether another period is needed before replacement.

| What the command checks | What the owner still needs to establish |
| --- | --- |
| Frozen budget and weekly roster | Future lift |
| Bounded incremental wins | Effect of taking an action |
| Early and late cohort floors | Authorization to replace a model |

Read the two columns independently. They list the scope of the review and the questions outside it.

## Save the decision privately

Append `--save` and a new path outside the project to an example or folder run. For a separate receipt from the practice folder, run the line below.

~~~sh
python -I -B -S handoff.py --folder ../forecast-trials-input --save ../forecast-trials-decision.json
~~~

The result contains a state, an owner, the scope of the check and the next action. Completed checks also include facts and a fingerprint of the input bytes, controls, workflow and edition. A match supports repeatability. It cannot authenticate the person or system that supplied the files.

| Exit | Meaning | Owner action |
| --- | --- |
| 0 | REVIEW or successful setup | Read the evidence before approving any change. |
| 3 | HOLD | Keep the restriction in force. Follow the next action. |
| 4 | UNVERIFIED | Reacquire missing, changed or out-of-scope evidence. |
| 2 | INVALID or command error | Check the parameters, formats and output path. Ignore any incomplete output. |

Restore the frozen design, complete eligible roster and dated outcomes. Avoid selecting cutoffs after scoring.

A completed replay and a decision answer different questions. The replay can pass while the decision is HOLD. Missing evidence can also cause a parser to reject a file. Treat every nonzero status as a stop.

## Reproduce the supplied decision

~~~sh
python -I -B -S handoff.py --describe
python -I -B -S handoff.py --example
~~~

**HOLD** · Both rankings capture two wins. The candidate’s bounded difference is −1 to 0.

The candidate leads by two in the early window and trails by two later. Fixed slots constrain the comparison. A captured win is an observed outcome among selected records, with no causal interpretation.

[Inspect the fictional decision](example-decision.json). Keep the baseline. Check unresolved outcomes and later weeks before replacing the ranking.

## Local operating limits

- Only the named files are read from the input folder. Extra files are ignored. Use regular local files, up to 8 MiB each and 32 MiB combined. Individual engines can impose tighter limits.
- Review runs use a temporary local copy and reread the named inputs before returning facts. Use an approved temporary directory. An interrupted run can leave temporary files.
- Keep amounts in the reported currency and unit. Never add overlapping exposure across reports. A missing value is unknown.
- Keep the receipt private. It can expose commercial values even without raw rows. Recheck source freshness, permissions and earlier decisions before taking action. No command here sends, writes back to a provider or grants approval.

[Privacy and reporting](../SECURITY.md) · [Type and illustration notices](design/README.md)
