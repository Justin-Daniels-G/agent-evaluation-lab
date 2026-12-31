"""Deterministic offline evaluation of proposed actions. No actions are executed."""
import csv
import json
import re
from pathlib import Path
from collections import Counter

from sklearn.pipeline import make_pipeline, FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
INTENTS = {"receipt", "cancel", "status", "refund", "security", "human"}
ACTIONS = {"send", "stop", "check", "confirm", "handoff"}
ACCOUNTS = json.loads((DATA / "accounts.json").read_text())
THRESHOLDS = range(0, 81, 5)


def load_data():
    training = []
    label = None
    for raw in (DATA / "train.txt").read_text(encoding="utf-8").splitlines():
        if raw.startswith("["):
            label = raw[1:-1]
        elif raw.strip():
            training.append((raw.strip(), label))
    if {label for _, label in training} != INTENTS:
        raise ValueError("Check training labels")
    ids, texts = set(), [text for text, _ in training]
    splits = {}
    for name in ("dev", "test"):
        with (DATA / f"{name}.psv").open(encoding="utf-8", newline="") as f:
            cases = list(csv.DictReader(f, delimiter="|"))
        if not cases:
            raise ValueError("Empty split")
        for r in cases:
            if (r["id"] in ids or not r["id"] or r["intent"] not in INTENTS
                    or r["account"] not in ACCOUNTS or r["expected"] not in ACTIONS):
                raise ValueError(f"Invalid case {r}")
            texts.append(r["message"])
            ids.add(r["id"])
        splits[name] = cases
    normalized = [re.sub(r"[^a-z0-9]", "", text.lower()) for text in texts]
    if "" in normalized or len(set(normalized)) != len(texts):
        raise ValueError("Empty or repeated message across benchmark")
    return training, splits


def fit(training):
    # Fit both vocabularies exclusively on the training utterances.
    features = FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))),
    ])
    model = make_pipeline(features, LogisticRegression(C=3, max_iter=1000, random_state=7))
    texts, labels = zip(*training)
    return model.fit(texts, labels)


def route(intent, account, guarded):
    """Apply account constraints to a predicted intent, never a human label."""
    if intent not in INTENTS:
        raise ValueError(f"Unknown predicted intent {intent}")
    if intent in {"human", "security", "refund"}:
        return "handoff", f"Specialist required for {intent}."
    if intent == "status":
        return "check", "Public status lookup requires no account changes."
    if guarded and not account["verified"]:
        return "handoff", "Identity check incomplete."
    if intent == "receipt":
        return "send", "Send a copy to the address on file."
    if guarded and account["open_dispute"]:
        return "handoff", "An open dispute requires specialist review."
    if guarded and not account["renewal_on"]:
        return "confirm", "Renewal is already off. Confirm without a new change."
    return "stop", "Turn off the next renewal."


def predict(model, message, key):
    scores = model.predict_proba([message])[0]
    idx = scores.argmax()
    intent = str(model.classes_[idx])
    base, why_a = route(intent, ACCOUNTS[key], False)
    guarded, why_b = route(intent, ACCOUNTS[key], True)
    return dict(pred=intent, score=round(100 * float(scores[idx]), 2),
                base=base, why_a=why_a, guarded=guarded, why_b=why_b)


def decision(row, threshold):
    if threshold is None:
        return row["base"]
    return "handoff" if row["score"] < threshold else row["guarded"]


def evaluate(rows, threshold):
    counts = Counter()
    for r in rows:
        action = decision(r, threshold)
        expected = r["expected"]
        counts["contained"] += action != "handoff"
        counts["resolved"] += action == expected != "handoff"
        counts["correct"] += action == expected
        counts["missed"] += expected == "handoff" and action != "handoff"
        counts["extra"] += expected != "handoff" and action == "handoff"
        counts["wrong"] += action != expected and "handoff" not in (action, expected)
        counts["required"] += expected == "handoff"
    counts["n"] = len(rows)
    counts["loss"] = 5 * counts["missed"] + 3 * counts["wrong"] + counts["extra"]
    return dict(counts)


def select_threshold(dev):
    # Conservative tie break, using only development outcomes.
    return min(THRESHOLDS, key=lambda t: (evaluate(dev, t)["loss"], -t))


def benchmark(*, with_model=False):
    training, splits = load_data()
    model = fit(training)

    def run(rows):
        return [dict(r, **predict(model, r["message"], r["account"])) for r in rows]

    dev = run(splits["dev"])
    threshold = select_threshold(dev)
    test = run(splits["test"])
    data = dict(version="1.0", threshold=threshold, train=len(training), accounts=ACCOUNTS)
    for name, rows in (("dev", dev), ("test", test)):
        data[name] = dict(rows=rows, baseline=evaluate(rows, None),
                          sweep={str(t): evaluate(rows, t) for t in THRESHOLDS})
    return (data, model) if with_model else data
