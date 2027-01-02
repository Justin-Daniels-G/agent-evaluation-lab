"""Run from the repository root with Python 3.12."""
import argparse
import csv
import json

from src.release import score
from src.behavior import ablation, suite
from src.lab import ROOT, ACCOUNTS, benchmark, decision, fit, load_data, predict, select_threshold


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", help="Try a fictional request without changing the fixtures")
    parser.add_argument("--account", choices=ACCOUNTS, default="A")
    args = parser.parse_args()
    if args.message is not None:
        if not args.message.strip():
            parser.error("--message must contain text")
        training, splits = load_data()
        model = fit(training)
        dev = [dict(r, **predict(model, r["message"], r["account"])) for r in splits["dev"]]
        t = select_threshold(dev)
        p = predict(model, args.message, args.account)
        print(json.dumps(explain(p, t), indent=2))
        return
    data, model = benchmark(with_model=True)
    probes = suite(model, data["threshold"])
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "metrics.json").write_text(payload + "\n", encoding="utf-8")
    t = data["threshold"]
    print("Development threshold", t)
    print("Test baseline", data["test"]["baseline"])
    print("Test candidate", data["test"]["sweep"][str(t)])
    rows = [dict(r, candidate=decision(r, t)) for r in data["test"]["rows"]]
    with (reports / "decisions.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with (reports / "behavior.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(probes[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(probes)
    (reports / "ablation.json").write_text(json.dumps(ablation(data), indent=2) + "\n", encoding="utf-8")
    template = ROOT / "web" / "template.html"
    html = template.read_text(encoding="utf-8").replace("__BENCHMARK__", payload.replace("<", r"\u003c"))
    html = html.replace("__PROBES__", json.dumps(probes, ensure_ascii=False).replace("<", r"\u003c"))
    release, _ = score()
    html = html.replace("__RELEASE__", json.dumps(release, separators=(",", ":")))
    (ROOT / "index.html").write_text(html, encoding="utf-8")


def explain(prediction, threshold):
    reason = prediction["why_b"]
    if prediction["score"] < threshold:
        reason = f"Model score {prediction['score']:.2f}% below {threshold}%. Transfer for review."
    return dict(prediction, threshold=threshold, final_action=decision(prediction, threshold),
                final_reason=reason)


if __name__ == "__main__":
    main()
