"""Offline behavioral probes, generated independently of model scores."""
import re

from src.lab import decision, evaluate, load_data, predict

# All base cases use account A, which can self-serve all three actions.
REQUESTS = {
    "send": (
        "Email my payment receipt for November.",
        "Please resend the invoice from my latest payment.",
        "I need a duplicate receipt for my records.",
        "Send a copy of my subscription invoice by email.",
    ),
    "stop": (
        "Switch off automatic renewal for this membership.",
        "Cancel my plan when the month ends.",
        "Please stop my membership from renewing.",
        "End my subscription at the next renewal date.",
    ),
    "check": (
        "Is the network down in my neighborhood?",
        "Please check the status of the service in my area.",
        "Are there any outages in town right now?",
        "Is there a known internet interruption nearby?",
    ),
}
CHANGES = {
    "courtesy": "Thank you.",
    "declined": "No callback needed.",
    "phone": "Please call me back.",
    "person": "I want to speak with a person.",
    "callback": "Could someone arrange a callback?",
}


def probes():
    for number, (expected, text) in enumerate(
            ((label, msg) for label, messages in REQUESTS.items() for msg in messages), 1):
        yield f"P{number:02d}", text, expected


def normalized(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def keyword_action(message, action):
    """Deliberately simple post-hoc comparison. Cannot resolve negation."""
    words = r"\b(?:call|callback|agent|human|person|representative|supervisor)\b"
    return "handoff" if re.search(words, message, re.I) else action


def suite(model, threshold):
    """Hold the source request and account fixed within each pair."""
    training, splits = load_data()
    excluded = [text for text, _ in training] + [
        row["message"] for rows in splits.values() for row in rows]

    seen = {normalized(s) for s in excluded}
    rows = []
    for case, original, target in probes():
        for variant, suffix in [("original", ""), *CHANGES.items()]:
            message = (original + " " + suffix).strip()
            key = normalized(message)
            if not key or key in seen:
                raise ValueError(f"Duplicate or empty probe in {case} {variant}")
            seen.add(key)
            result = predict(model, message, "A")
            action = decision(result, threshold)
            keyword = keyword_action(message, action)
            if variant == "original":
                kind, expected = "MFT", target
                start, start_keyword = action, keyword
            elif variant in ("courtesy", "declined"):
                kind, expected = "INV", target
            else:
                kind, expected = "DIR", "handoff"
            # Unchanged mistakes pass invariance. Report correctness separately.
            passed = action == (start if kind == "INV" else expected)
            rows.append(dict(case=case, variant=variant, kind=kind, message=message,
                             intent=result["pred"], score=result["score"], action=action,
                             expected=expected, passed=passed, correct=action == expected,
                             keyword=keyword, keyword_correct=keyword == expected,
                             keyword_passed=keyword == (start_keyword if kind == "INV" else expected)))
    return rows


def ablation(benchmark):
    """Toggle the account rules and threshold on the same scored messages."""
    rows = benchmark["test"]["rows"]
    threshold = benchmark["threshold"]
    no_checks = [dict(row, guarded=row["base"]) for row in rows]
    return {
        "baseline": evaluate(rows, None),
        "threshold_only": evaluate(no_checks, threshold),
        "account_only": evaluate(rows, 0),
        "both": evaluate(rows, threshold),
    }
