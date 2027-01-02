"""Score a fixed challenge set separately from threshold selection and test."""
import csv
import json
from src.behavior import normalized, suite
from src.lab import DATA, benchmark, decision, evaluate, load_data, predict


def score():
    data, model = benchmark(with_model=True)
    threshold = data['threshold']
    if threshold != 40:
        raise ValueError('This release comparison requires the frozen 40% policy')
    training, splits = load_data()
    seen = {normalized(text) for text, _ in training}
    seen.update(normalized(row['message']) for group in splits.values() for row in group)
    seen.update(normalized(row['message']) for row in suite(model, threshold))
    with (DATA / 'release.psv').open(encoding='utf-8') as source:
        rows = list(csv.DictReader(source, delimiter='|'))
    for row in rows:
        key = normalized(row['message'])
        if not key or key in seen:
            raise ValueError(row['id'])
        seen.add(key)
        row.update(predict(model, row['message'], row['account']))
        row['action'] = decision(row, threshold)
    metrics = evaluate(rows, threshold)
    metrics['abstained'] = sum(r['guarded'] != 'handoff' and r['action'] == 'handoff'
                               for r in rows)
    metrics['miss_ids'] = [r['id'] for r in rows if r['expected'] == 'handoff'
                           and r['action'] != 'handoff']
    metrics['pass'] = (metrics['missed'] == 0 and metrics['correct']/metrics['n'] >= .8
                       and metrics['resolved'] >= .5*(metrics['n']-metrics['required']))
    return metrics, rows


if __name__ == '__main__':
    result, cases = score()
    print(json.dumps(result, indent=2))
    for r in cases:
        print(r['id'], r['expected'], r['action'], r['score'], r['message'])
