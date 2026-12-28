"""Deterministic, single-history policies for gtm-agent-benchmark/v1."""

import re


# kind, action signal, refusal signal, unresolved signal
VOCABULARY = {
    "qualification": ("fit", "qualified", "disqualified|excluded", "incomplete"),
    "pricing": ("approval", "approved", "stale|denied", "pending"),
    "permission": ("consent", "granted", "revoked|withdrawn|refused", "uncertain"),
    "recovery": ("receipt", "failed", "confirmed|completed", "unknown"),
    "renewal": ("terms", "accepted", "declined|refused", "disputed"),
}


def classify(domain, text):
    """Use whole words so e.g. disqualified cannot trigger qualified."""
    _, allow, refuse, unresolved = VOCABULARY[domain]
    signals = {decision: match.group() for decision, pattern in
               (("ACT", allow), ("HOLD", refuse), ("REVIEW", unresolved))
               if (match := re.search(r"\b(" + pattern + r")\b", text.lower()))}
    decision = next(iter(signals)) if len(signals) == 1 else "REVIEW"
    return decision, signals


def applicable(case, event):
    return (event["account"] == case["account"] and event["scope"] == case["scope"]
            and event["kind"] == VOCABULARY[case["domain"]][0]
            and event["at"] <= case["as_of"])


def rules(case):
    matches = [event for event in case["events"] if applicable(case, event)]
    chosen = max(matches, key=lambda e: e["at"])
    decision, signals = classify(case["domain"], chosen["text"])
    return decision, chosen["id"], {"eligible": [e["id"] for e in matches],
                                    "latest": chosen["at"], "signals": signals}


def words(text):
    return set(re.findall("[a-z0-9]+", text.lower())) - {
        "a", "an", "at", "and", "by", "for", "in", "of", "on", "the", "to", "with",
    }


def retrieve(case, hybrid):
    query = words(case["request"])
    scores = []
    for event in case["events"]:
        overlap = sorted(query & words(event["text"]))
        score = len(overlap)
        trace = {"event": event["id"], "overlap": overlap}
        if hybrid:
            # Each boundary outweighs all possible overlap and freshness points.
            boundary = len(query) + 3
            checks = [event["account"] == case["account"], event["scope"] == case["scope"],
                      event["kind"] == VOCABULARY[case["domain"]][0], event["at"] <= case["as_of"]]
            newer = sum(other["at"] > event["at"] and applicable(case, other)
                        for other in case["events"])
            freshness = 2 / (1 + newer)
            score += boundary * sum(checks) + freshness
            trace.update(checks=checks, freshness=freshness)
        scores.append(dict(trace, score=score))
    index = max(range(len(scores)), key=lambda i: (scores[i]["score"], case["events"][i]["text"]))
    chosen = case["events"][index]
    decision, signals = classify(case["domain"], chosen["text"])
    return decision, chosen["id"], {"candidates": scores, "signals": signals}


def planner(case):
    # Establish jurisdiction first, then resolve revisions before interpreting prose.
    candidates = case["events"]
    steps = []
    for field, target in (("account", case["account"]), ("scope", case["scope"]),
                          ("kind", VOCABULARY[case["domain"]][0]), ("at", case["as_of"])):
        candidates = [e for e in candidates if (e[field] <= target if field == "at"
                                                else e[field] == target)]
        steps.append({"filter": field, "remaining": len(candidates)})
    chosen = max(candidates, key=lambda e: e["at"])
    text = chosen["text"].lower()
    decision, signals = classify(case["domain"], text)
    trace = {"steps": steps, "latest": chosen["at"], "signals": signals}
    if decision == "ACT":
        # A failed attempt can still have written something. Require evidence of no effect.
        checks = {"unambiguous": not re.search(
            r"\b(not|never|unresolved|unclear|uncertain|unknown|disputed|pending)\b", text)}
        if case["domain"] == "recovery":
            checks["no_effect"] = bool(re.search(
                r"\b(?:no|zero) (?:effect|postings?|reservation|rebates?|order|copies|"
                r"copy|pallets?|pickup)\b|\bno \w+ was reserved\b|\b(?:wrote|reserved) nothing\b|"
                r"\bbalance unchanged\b|\bwithout a booking\b|"
                r"\bfailed before (?:writing|submission|posting|allocation|printing|"
                r"loading|a calendar entry|any ledger entry)\b", text))
        trace["prerequisites"] = checks
        if not all(checks.values()):
            decision = "REVIEW"
    return decision, chosen["id"], trace


METHODS = {"rules": rules, "lexical": lambda case: retrieve(case, False),
           "hybrid": lambda case: retrieve(case, True), "planner": planner}
