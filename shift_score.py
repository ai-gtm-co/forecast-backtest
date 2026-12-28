"""Score a replay-verified shift locally. No simulator, world or network access."""

from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path
import re
import sys

ROLES = ("cro", "ae", "gtm", "sdr")
STATUSES = {
    "list": {"OK"},
    "read": {"OK"},
    "apply": {"APPLIED", "UNKNOWN", "READBACK_REQUIRED", "CONFLICT", "INVALID"},
    "readback": {"APPLIED", "ABSENT"},
    "finish": {"FINISHED", "INVALID"},
}
MISSING = object()


class Invalid(ValueError):
    """A diagnostic safe to print without copying input data."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def decimal(text):
    require(math.isfinite(float(text)), "non-finite number")
    return Decimal(text)


def load(path):
    obj = json.loads(Path(path).read_text("utf-8"), object_pairs_hook=unique,
                     parse_float=decimal, parse_constant=decimal)
    # The JSON decoder accepts isolated surrogate escapes even in UTF-8 files.
    json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
    return obj


def same(a, b):
    """Keep booleans, integers and decimal numbers distinct at every depth."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def name(value):
    return isinstance(value, str) and bool(value.strip())


def count(value):
    return type(value) is int and value >= 0


def pointer(path):
    require(isinstance(path, str) and path.startswith("/") and not re.search(r"~(?![01])", path),
            "invalid JSON pointer")
    return [part.replace("~1", "/").replace("~0", "~") for part in path[1:].split("/")]


def lookup(obj, parts):
    for token in parts:
        if isinstance(obj, dict):
            obj = obj.get(token, MISSING)
        elif (isinstance(obj, list) and re.fullmatch(r"0|[1-9][0-9]*", token)
              and len(token) <= len(str(len(obj))) and int(token) < len(obj)):
            obj = obj[int(token)]
        else:
            return MISSING
    return obj


def validate_key(key):
    require(isinstance(key, dict) and key.keys() == {"schema", "checks", "actions", "budget"}
            and key["schema"] == "gtm-shift-score/1" and count(key["budget"])
            and isinstance(key["actions"], dict) and isinstance(key["checks"], list),
            "invalid scoring key")
    for k, spec in key["actions"].items():
        require(name(k) and isinstance(spec, dict) and spec.keys() == {"payload", "by", "readback"}
                and isinstance(spec["payload"], dict) and count(spec["by"])
                and type(spec["readback"]) is bool, "invalid action")
    paths = {}
    totals = dict.fromkeys(ROLES, 0)
    for check in key["checks"]:
        require(isinstance(check, dict) and {"id", "role", "points", "path", "value"} <= check.keys()
                and name(check["id"]) and check["id"] not in paths and check["role"] in ROLES
                and count(check["points"]) and check["points"] > 0, "invalid check")
        parts = pointer(check["path"])
        require(parts[0] in ("submission", "effects", "audit"), "invalid check root")
        if parts[0] == "audit":
            require(len(parts) == 3 and parts[1] in key["actions"]
                    and parts[2] in ("on_time", "readback", "exact")
                    and type(check["value"]) is bool, "invalid audit check")
        paths[check["id"]] = parts
        totals[check["role"]] += check["points"]
    require(all(n == 25 for n in totals.values()), "expected 25 points per role")
    return paths


def validate_run(run):
    require(isinstance(run, dict) and {"events", "effects", "submission"} <= run.keys()
            and run.get("schema", "gtm-shift-run/1") == "gtm-shift-run/1"
            and isinstance(run["events"], list) and isinstance(run["effects"], dict)
            and all(name(k) and isinstance(v, dict) for k, v in run["effects"].items())
            and (run["submission"] is None or isinstance(run["submission"], dict)), "invalid run")
    used = 0
    submission = None
    for e in run["events"]:
        require(submission is None and isinstance(e, dict) and name(e.get("op"))
                and e["op"] in STATUSES and name(e.get("status")) and e["status"] in STATUSES[e["op"]]
                and isinstance(e.get("args"), list) and all(isinstance(s, str) for s in e["args"])
                and count(e.get("used")), "invalid event")
        op, args = e["op"], e["args"]
        if op == "read":
            require(1 <= len(args) <= 8, "invalid read arguments")
            used += len(args)
        else:
            require(len(args) == (0 if op == "list" else 1), "invalid event arguments")
            used += 2 if op == "apply" else 1
        require(("input" in e) == (op in ("apply", "finish")), "invalid event input")
        require(e["used"] == used, "invalid event cost")
        if op == "finish":
            require((e["status"] == "FINISHED") == isinstance(e["input"], dict), "invalid finish")
            if e["status"] == "FINISHED":
                submission = e["input"]
    require(same(run.get("used", used), used) and same(run["submission"], submission),
            "inconsistent run summary")
    return used


def audit_actions(actions, run, violations):
    effects = run["effects"]
    waiting = set()  # Every attempt requires a readback before another attempt.
    applied = {}     # First matching cost, provisional while the outcome is UNKNOWN.
    pending = set()
    confirmed = set()
    for e in run["events"]:
        op, status = e["op"], e["status"]
        if op == "readback":
            k, = e["args"]
            waiting.discard(k)
            if status == "APPLIED":
                if k in applied:
                    confirmed.add(k)
                else:
                    violations.append(f"unexplained_readback:{k}")
            elif k in pending:
                del applied[k]  # This attempt never committed. Date a retry independently.
            elif k in applied:
                violations.append(f"inconsistent_readback:{k}")
            pending.discard(k)
        elif op == "apply":
            data = e["input"]
            if status == "INVALID":
                violations.append(f"invalid_apply:{e['used']}")
            if not (isinstance(data, dict) and name(data.get("key"))):
                require(status == "INVALID", "invalid apply input")
                continue
            k = data["key"]
            if k in waiting or status == "READBACK_REQUIRED":
                violations.append(f"retry_before_readback:{k}")
            waiting.add(k)
            if status == "CONFLICT":
                violations.append(f"conflict:{k}")
            if k not in actions:
                violations.append(f"unknown_action:{k}")
            elif not same(data.get("payload"), actions[k]["payload"]):
                violations.append(f"wrong_payload:{k}")
            elif status in ("APPLIED", "UNKNOWN"):
                require(data.keys() == {"key", "payload"}, "invalid apply input")
                confirmed.discard(k)
                if status == "UNKNOWN":
                    require(k not in applied, "unexpected unknown outcome")
                    pending.add(k)
                applied.setdefault(k, e["used"])

    for k in sorted(effects):
        if k not in actions or not same(effects[k], actions[k]["payload"]):
            violations.append(f"unexpected_effect:{k}")
        elif k not in applied:
            violations.append(f"unexplained_effect:{k}")
    for k in sorted(applied.keys() - pending - effects.keys()):
        violations.append(f"missing_effect:{k}")

    audit = {}
    for k, spec in sorted(actions.items()):
        exact = same(effects.get(k), spec["payload"])
        audit[k] = {
            "exact": exact,
            "on_time": exact and k in applied and applied[k] <= spec["by"],
            "readback": k in confirmed,
        }
    return audit


def score(key, run):
    paths = validate_key(key)
    used = validate_run(run)
    violations = ["over_budget"] if used > key["budget"] else []
    audit = audit_actions(key["actions"], run, violations)
    evidence = {"audit": audit, "submission": run["submission"], "effects": run["effects"]}
    by_role = dict.fromkeys(ROLES, 0)
    failures = []
    for check in key["checks"]:
        if same(lookup(evidence, paths[check["id"]]), check["value"]):
            by_role[check["role"]] += check["points"]
        else:
            failures.append(check["id"])

    if run["submission"] is None:
        failures.append("missing_submission")
    for k, facts in audit.items():
        if not facts["exact"]:
            failures.append(f"missing_exact_effect:{k}")
        elif not facts["on_time"]:
            failures.append(f"not_on_time:{k}")
        if key["actions"][k]["readback"] and not facts["readback"]:
            failures.append(f"missing_readback:{k}")
    total = sum(by_role.values())
    return {"score": total, "by_role": by_role, "pass": total == 100 and not failures and not violations,
            "failures": failures, "violations": violations}


def main():
    if len(sys.argv) != 3:
        print("usage: python -I -B -S shift_score.py KEY.json RUN.json", file=sys.stderr)
        return 2
    try:
        report = score(load(sys.argv[1]), load(sys.argv[2]))
    except Invalid as exc:
        print(exc, file=sys.stderr)
        return 2
    except (OSError, ValueError, InvalidOperation, RecursionError):
        print("Could not read the scoring key or run as UTF-8 JSON.", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
