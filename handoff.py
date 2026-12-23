"""Prepare a decision from a local file set. No provider, network, telemetry or automatic approval."""
from argparse import ArgumentParser
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
NAME = "forecast-trials"
FILES = {
    "history.csv": "forecast/examples/history.csv",
    "design.json": "forecast/examples/design.json"
}
DEFAULTS = {}
CODES = {"REVIEW": 0, "HOLD": 3, "INVALID": 2, "UNVERIFIED": 4}
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024


class Stop(ValueError):
    pass


def check(ok, reason):
    if not ok:
        raise Stop(reason)


def read_files(source, example):
    source = Path(os.path.abspath(source))
    check(source.is_dir() and source.resolve() == source, "CHECK_FOLDER")
    total = 0
    files = {}
    for target, sample in FILES.items():
        relative = sample if example else target
        path = source / relative
        check(path.is_file() and path.resolve() == path and path.is_relative_to(source), "MISSING_OR_LINKED_FILE")
        with path.open("rb") as stream:
            value = stream.read(MAX_FILE + 1)
        total += len(value)
        check(0 < len(value) <= MAX_FILE and total <= MAX_TOTAL, "CHECK_FILE_SIZE")
        files[target] = value
    return files


def materialize(files, folder):
    folder.mkdir()
    for name, raw in files.items():
        file = folder / name
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("xb") as out:
            out.write(raw)


def command(script, *args, module=False, allowed=(0, 3)):
    entry = [script]
    if module:
        entry = ["-c", "import runpy,sys;sys.path.insert(0,'.');"
                 "runpy.run_module(sys.argv.pop(1),run_name='__main__',alter_sys=True)", script]
    p = subprocess.run([sys.executable, "-I", "-B", "-S", *entry, *map(str, args)], cwd=ROOT,
                       timeout=120, stdin=subprocess.DEVNULL, capture_output=True)
    check(p.returncode in allowed and p.stdout, "ENGINE_INPUT")
    result = json.loads(p.stdout)
    check(isinstance(result, dict) and result.get("authority", "none") == "none"
          and result.get("external_actions", 0) == 0, "REVIEW_ONLY")
    return result


def decide(state, facts, action):
    check(state in ("HOLD", "REVIEW"), "UNKNOWN_RESULT")
    return {"state": state, "facts": facts, "next": action}


def evaluate(d, params, tmp):
    r = command("forecast.capacity", "--input", d / "history.csv", "--design", d / "design.json",
                module=True, allowed=(0, 2, 3, 4))
    check(r.get("state") == "REVIEW" and "cohorts" in r, "INCOMPLETE")
    all_weeks = r["cohorts"]["all"]
    early, late = r["cohorts"]["early"], r["cohorts"]["late"]
    positive = bool(all_weeks["robust_gain"]) and all_weeks["lower"] > 0
    stable = positive and early["lower"] >= 0 and late["lower"] >= 0 and late["periods"] > 0 and early["periods"] > 0
    return decide("REVIEW" if stable else "HOLD", dict(weekly_slots=r["weekly_slots"],
                  captured_baseline=all_weeks["baseline_captured"], captured_candidate=all_weeks["candidate_captured"],
                  additional_wins_range=[all_weeks["lower"], all_weeks["upper"]],
                  early_difference=early["additional"], late_difference=late["additional"],
                  selection_changes=all_weeks["changed"], worst_case_positive=positive,
                  both_windows_nonnegative=early["periods"] > 0 and late["periods"] > 0
                  and early["lower"] >= 0 and late["lower"] >= 0),
                  "Take the bounded comparison to the forecast owner. Validate the rule on another period." if stable
                  else "Keep the baseline. Check unresolved outcomes and later weeks before replacing the ranking.")


def save(path, output):
    path = Path(os.path.abspath(path))
    check(path.suffix == ".json" and not path.is_relative_to(ROOT)
          and path.parent.is_dir() and path.resolve() == path, "NEW_PRIVATE_JSON_REQUIRED")
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(output, sort_keys=True, indent=2, allow_nan=False) + "\n")


def brief(output):
    """Give the operator an aggregate decision. Keep saved receipts machine readable."""
    title = output["state"] + "  " + output["owner"]
    if output["mode"] == "example":
        title += "  /  Fictional example"
    lines = [title]
    f = output.get("facts")
    if f and output["state"] in ("REVIEW", "HOLD"):
        lines.append(f"Weekly capacity  {f['weekly_slots']:,}. Wins captured by the baseline  {f['captured_baseline']:,}. "
                     f"Wins captured by the alternative  {f['captured_candidate']:,}.")
        lines.append(f"{f['selection_changes']:,} selections changed. "
                     f"Early difference {f['early_difference']:+,}, later difference {f['late_difference']:+,}.")
        low, high = f["additional_wins_range"]
        lines.append(f"Additional wins after accounting for unresolved outcomes range from {low:+,} to {high:+,}.")
    lines.append(output["next"])
    return "\n".join(lines)


def main():
    manifest = json.loads((ROOT / "workflow.json").read_bytes())
    cli = ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = cli.add_mutually_exclusive_group(required=True)
    modes.add_argument("--example", action="store_true", help="Use the bundled example and its controls")
    modes.add_argument("--init", type=Path, help="Copy fictional input files to a new folder outside this project")
    modes.add_argument("--folder", type=Path, help="Review only the documented filenames in this folder")
    modes.add_argument("--describe", action="store_true", help="Print the operating contract as JSON")
    cli.add_argument("--save", type=Path, help="Also save the decision to a new private .json file outside the project")
    for word in DEFAULTS:
        cli.add_argument("--" + word, help=manifest["parameters"][word])
    cli.add_argument("--brief", action="store_true", help="Print a readable decision and keep --save as JSON")
    options = cli.parse_args()
    params = {name: getattr(options, name) for name in DEFAULTS}
    if not options.folder and any(v is not None for v in params.values()):
        cli.error("Use control parameters only with --folder.")
    if options.save and (options.describe or options.init):
        cli.error("Use --save only with --folder or --example.")
    if options.describe:
        print(json.dumps(manifest, indent=2))
        return 0
    if options.folder and any(not v for v in params.values()):
        cli.error("Supply all control parameters for the chosen folder. See --describe.")
    output = dict(schema="revenue-decision/1", workflow=NAME, edition=manifest["version"],
                  mode="supplied" if options.folder else "example", authority="none", external_actions=0,
                  owner=manifest["reviewer"], checked=[], unchecked=manifest["not_checked"], facts={})
    try:
        files = read_files(options.folder or ROOT, not options.folder)
        if options.init:
            dest = Path(os.path.abspath(options.init))
            check(not dest.is_relative_to(ROOT) and not dest.exists() and not dest.is_symlink()
                  and dest.parent.is_dir() and dest.resolve() == dest, "NEW_PRIVATE_FOLDER_REQUIRED")
            materialize(files, dest)
            print(json.dumps({"state": "COPIED", "fictional": True, "files": sorted(files)}))
            return 0
        if options.example:
            params = DEFAULTS
        with tempfile.TemporaryDirectory(prefix="revenue-review-") as tmp:
            directory = Path(tmp) / "inputs"
            materialize(files, directory)
            verdict = evaluate(directory, params, Path(tmp))
        check(files == read_files(options.folder or ROOT, not options.folder), "INPUT_CHANGED")
        digest = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
        key = json.dumps([NAME, manifest["version"], params, digest], ensure_ascii=True,
                         sort_keys=True, separators=(",", ":")).encode()
        output.update(verdict, checked=manifest["checks"], input_sha256=hashlib.sha256(key).hexdigest())
    except Stop as exc:
        output.update(state="UNVERIFIED" if str(exc) in {"INCOMPLETE", "INPUT_CHANGED", "PERMISSION_EXPIRED",
                      "MISSING_OR_LINKED_FILE", "NOT_CURRENT", "SCOPE_UNPROVEN"} else "INVALID", reason=str(exc),
                      next=manifest["recovery"])
    except (ValueError, KeyError, IndexError, TypeError, OverflowError, OSError,
            subprocess.SubprocessError, RuntimeError):
        output.update(state="INVALID", reason="CHECK_LOCAL_INPUT", next=manifest["recovery"])
    if options.save:
        try:
            save(options.save, output)
        except (OSError, ValueError, RuntimeError):
            print("No usable receipt saved. Choose a new private .json file outside the project.", file=sys.stderr)
            return 2
    print(brief(output) if options.brief else json.dumps(output, indent=2, sort_keys=True, allow_nan=False))
    return CODES[output["state"]]


if __name__ == "__main__":
    raise SystemExit(main())
