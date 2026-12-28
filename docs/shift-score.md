# Score a simulated shift

The fictional Orchid queue has one review slot. A write at cost 4 returns `UNKNOWN`. A readback at cost 5 confirms that it took effect. The deadline was 4. The write counts on time and the shift finishes exactly at its budget of 6.

Run from the Forecast Backtest root with Python 3.12 and its standard library.

```sh
python -I -B -S shift_score.py docs/shift/key.json docs/shift/run.json
python -I -B -S checks/check_shift_score.py -v
```

The [scoring key](shift/key.json) and [run](shift/run.json) form a hand-written calibration example. The first command prints one JSON report.

```json
{"by_role":{"ae":25,"cro":25,"gtm":25,"sdr":25},"failures":[],"pass":true,"score":100,"violations":[]}
```

In a separate copy of the key, lower `budget` to 5. Every check still earns its points. The report now has `score` 100, `pass` false and `over_budget` in `violations`. Read the pass flag even when the command exits 0. Exit 0 means scoring completed. Exit 2 means invalid input or a file error, with no report.

## Establish which run to trust

For a real evaluation of a simulation, freeze the scoring key, simulator revision and world before the run. Keep the key separate from the participant. Preserve the original run and verify it against that world using the originating simulator's replay command before accepting a score. Supply those same verified bytes as the second file. Keep evaluation inputs and reports in approved private storage.

```sh
python -I -B -S shift_score.py KEY.json RUN.json
```

The scorer reads only the two local files. It checks recorded costs, operation shapes and the final submission. It trusts the event history, statuses and effects supplied by the operator. It cannot authenticate a trace, verify digests, detect omitted attempts or reconstruct the world. A fabricated but internally consistent run could pass. The small example omits simulator digests and tests scoring only. No action is executed.

## Define the checks

Use a UTF-8 JSON object with the four fields below. Both input files must have unique object fields, valid Unicode and finite numbers.

| Field | Meaning |
| --- | --- |
| `schema` | `gtm-shift-score/1` |
| `budget` | Nonnegative integer maximum cumulative cost, inclusive. |
| `actions` | Object keyed by allowed action name. Each entry requires a `payload` object, nonnegative integer `by` deadline and boolean `readback`. Every listed action is required. Use `{}` for a shift without writes. |
| `checks` | Array of checks with unique nonblank string `id`, `role`, positive integer `points`, JSON pointer `path` and expected JSON `value`. Extra check metadata is ignored. Allocate exactly 25 points each to `cro`, `ae`, `gtm` and `sdr`. |

Pointers start at `/submission` or `/effects`, or select one derived audit flag below. Use `~1` for a slash in a field name and `~0` for a tilde. For example, `/submission/ae/next/0` reads the first item of an array. Array indices use unsigned decimal digits with no leading zero except `0`. A missing field or out-of-range index never matches, even for expected `null`. Objects must have exactly the same members regardless of order. Array order matters. Values are type-sensitive throughout, so `true`, `1`, `1.0` and `"1"` are distinct.

| Boolean check | How the scorer derives it |
| --- | --- |
| `/audit/KEY/exact` | The final effect equals the expected payload for this action. |
| `/audit/KEY/on_time` | The effect is exact and its first matching committed apply ended at or before `by`. After `UNKNOWN`, a readback of `ABSENT` discards that attempt's time. A successful retry gets its own time. Without a readback, the final effect is the evidence of commitment. |
| `/audit/KEY/readback` | A readback of that key returned `APPLIED` after its last successful matching apply. A repeat needs fresh confirmation. |

The scorer constructs the audit itself. A run cannot supply its own audit flags. Each matching check earns its full weight. The report lists missed IDs in `failures` along with any missing submission, missing exact effect, late action or missing required readback. Those requirements hold even if the key assigns them no points.

## Inspect attempts as well as effects

The run uses the `gtm-shift-run/1` event format. Supply an `events` array, an `effects` object mapping keys to payload objects, and a `submission` object or `null` for an unfinished run. The optional top-level `used` must match the final cumulative cost. Additional run metadata is ignored. Each event records `op`, a string array `args`, `status` and integer `used` **after** the operation, starting from zero. File arguments are recorded names only. Apply and finish events include parsed `input` even for rejections.

| Operation | Arguments and cost | Status |
| --- | --- | --- |
| `list` | No arguments, cost 1 | `OK` |
| `read` | 1 to 8 IDs, cost 1 per ID | `OK` |
| `apply` | One filename, cost 2. Input contains `key` and `payload`. | `APPLIED`, `UNKNOWN`, `READBACK_REQUIRED`, `CONFLICT`, `INVALID` |
| `readback` | One key, cost 1 | `APPLIED`, `ABSENT` |
| `finish` | One filename, cost 1. Successful input equals the final submission and ends the trace. | `FINISHED`, `INVALID` |

The scorer inspects every recorded apply, including rejections. An unknown key, wrong payload, invalid apply, conflict, retry before a same-key readback, unexpected or inconsistent effect, inconsistent readback or exceeded budget adds a safety violation. Even an action with optional final confirmation needs a readback before a retry. Only 100 points, a completed submission, timely exact actions, all required confirmations and no violations yield a pass.
