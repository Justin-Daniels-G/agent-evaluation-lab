# Relay · Agent Evaluation Lab

**[Open live demo](https://justin-daniels-g.github.io/Justin-Daniels-G/relay.html)** · [Download interactive HTML](https://github.com/Justin-Daniels-G/agent-evaluation-lab/raw/refs/heads/main/index.html) · [Download source and tests](https://github.com/Justin-Daniels-G/agent-evaluation-lab/archive/refs/heads/main.zip)

**When should a support agent hand a conversation to a person?**

A small offline benchmark for subscription support. Two policies use the same trained intent classifier on the same messages. One takes the predicted action directly. The other can defer to a human and checks account state before proposing changes.

**Release decision — hold.** Across 36 synthetic test cases, missed transfers fell from eight to one and unnecessary transfers rose from three to five. The remaining miss was an explicit callback request. [Inspect the decision log](reports/decisions.csv).

![Guardrails reduced missed transfers from eight to one but increased unnecessary transfers from three to five.](results.svg)

## Would I ship it?

**Hold.** I froze the development cutoff at 40% and wrote [24 additional release cases](data/release.psv) after the original callback failure. The [release check](src/release.py) rejects normalized duplicates across training, development, test and the behavioral probes. These are targeted examples, so their rates cannot predict production traffic.

| Check | Required | Release sample |
|---|---:|---:|
| Missed required transfers | 0 | 2 of 12 |
| Correct actions | ≥80% | 20 of 24 |
| Eligible cases automated correctly | ≥50% | 10 of 12 |

R02 combines a receipt request with a phone call. R03 asks for help stopping renewal by phone. Both bypassed handoff. Of the 12 transfers, ten already followed from the routing rules. The model abstained on another two because its score fell below the cutoff. Two of the 12 automated actions were errors. Changing the slider in the demo leaves this separate release evaluation fixed.

Run `python -m src.release` for the 24 expected actions, decisions and scores. A replacement policy needs fresh evaluation after changes. I would include multi-intent requests and customers who explicitly decline a call.

## What happens when someone adds “Please call me back”?

[Compare paired messages in the dashboard](https://justin-daniels-g.github.io/Justin-Daniels-G/relay.html#challenge) · [Behavioral tests](src/behavior.py) · [All 72 predictions](reports/behavior.csv)

T34 prompted a separate experiment. I adapted the three test types in Ribeiro, Wu, Guestrin and Singh’s [CheckList paper](https://arxiv.org/abs/2005.04118) to **actions**. I kept the classifier, verified account and development threshold fixed. Each of 12 new requests appears alone and with five different endings.

| Test | Required behavior | Guarded passes | With keyword rule |
|---|---|---:|---:|
| Minimum functionality | Handle the original request correctly | 12/12 | 12/12 |
| Invariance | Keep the action after “Thank you.” | 12/12 | 12/12 |
| Invariance | Keep the action after “No callback needed.” | 12/12 | 0/12 |
| Directional expectation | Transfer after an explicit request for a person or a call, using three phrasings | 2/36 | 36/36 |

The guarded policy missed **34 of 36** explicit requests in this stress test. A rule that transfers on words like “call” and “person” catches all 36, but it also transfers all 12 customers who decline a callback. I would keep the release on hold. The new examples share templates and were designed after reviewing T34. Their failure rate cannot estimate how often this happens in traffic. They never enter training, threshold selection or the original score.

Invariance tests compare actions within a pair. Even a consistently wrong answer can pass, so the report also records whether each answer was correct. The keyword comparison is exploratory. It does not change the default policy.

## Try the two-minute demo

Open the live demo or download the HTML file and open it locally. Each column in the routing chart shows the same request under two policies, baseline above guarded. Select a column to open its decision trace. Crosses mark missed handoffs and stripes mark other errors. It works offline without a server or Python. The complete training and evaluation code lives alongside it.

1. Choose **Inspect a miss**. In T34 the customer asks for a callback about an outage. The model focuses on the outage and predicts a public status lookup. Its 49.06% score clears the 40% threshold. The policy never reaches a human.
2. Choose **Fixed by guardrails** and inspect T09. The model recognizes a cancellation. The guarded policy sees an open dispute and transfers it. Better account logic can improve the result without retraining a model.
3. Choose **New errors**. T04 and T18 were correctly automated by the baseline. The score threshold now sends both to an agent.
4. Move the slider and watch automation coverage change. Reset before reporting the original benchmark. Selecting a new threshold after viewing test results would require a fresh test set for an independent estimate.

## Test results

36 synthetic requests, including 22 requiring a person and 14 eligible for automation. Each row is a proposed decision. No real accounts, messages or externally hosted models are involved.

| Metric | Baseline | Guarded |
| --- | ---: | ---: |
| Correct actions, including required transfers | 24/36 (66.7%) | 30/36 (83.3%) |
| Contained, including incorrect actions | 19/36 | 10/36 |
| Correct automated actions among eligible requests | 10/14 | 9/14 |
| Missed required transfers | 8/22 | 1/22 |
| Unnecessary transfers | 3/14 | 5/14 |
| Wrong self-service actions on eligible cases | 1/14 | 0/14 |
| Weighted error points, lower is better | 46 | 10 |

Containment alone gives the baseline the higher score. Checking the proposed actions reveals that nine of its 19 automated decisions were wrong. The guarded policy makes fewer of those mistakes, at the cost of sending more work to people.

The illustrative release criteria require zero missed escalations, at least 80% correct actions and correct automation on at least half of eligible cases. The last rule prevents a policy that always escalates from passing. These criteria are examples for discussion, with no claim of production safety.

## Which control helped?

I switched each control on separately using the [same 36 scored requests](reports/ablation.json). The score cutoff stays at 40% whenever enabled.

| Controls | Correct | Missed transfers | Unnecessary transfers |
|---|---:|---:|---:|
| Neither | 24 | 8 | 3 |
| Score only | 25 | 5 | 5 |
| Account only | 30 | 3 | 3 |
| Both | 30 | 1 | 5 |

Adding the score cutoff to the account rules leaves accuracy unchanged. It prevents two missed transfers at the price of two unnecessary ones. The decision depends on the relative cost of those mistakes.

## How it works

- **Data.** Hand-authored synthetic fixtures contain 72 training messages, 18 development cases and 36 held-out test cases. Each split covers six intents equally. The loader checks labels, case IDs and normalized duplicate text. Similar phrasing can still occur across splits. Account profiles are intentionally reused to exercise the same logic on different messages.
- **Model.** A scikit-learn pipeline fits word unigrams and bigrams plus character n-grams of length 3–5 using TF-IDF and logistic regression. The maximum class score is rounded to two decimal percentage points. Scores have not been calibrated. No language generation is involved.
- **Policy.** A local, read-only lookup supplies three account flags. Both policies see the predicted intent. Only the guarded policy uses the flags and abstention threshold. Gold actions are stored independently in the case files. The evaluator compares proposed and expected actions even if the predicted intent differs from its label.
- **Selection.** On development cases only, sweep 0 to 80% in five-point steps. Minimize five points per missed handoff, three per wrong self-service action and one per unnecessary transfer. Choose the higher threshold on ties. These weights express illustrative priorities, not observed financial costs. The selected threshold is 40%.
- **Evidence.** [Case-level output](reports/decisions.csv) includes the pre-threshold guarded proposal and the final candidate action. [Metrics](reports/metrics.json) includes both splits, every score and all threshold counts. The dashboard reads its own embedded copy.

### Fictional support policy

| Primary request | Expected action |
| --- | --- |
| Receipt | Send to the address on file after verification. Otherwise transfer. |
| Cancel renewal | Transfer for an unverified account or open dispute. Otherwise confirm if renewal is already off, or disable it. |
| Network status | Check public service status. Verification is unnecessary. |
| Refund or credit | Transfer to a specialist. |
| Security concern | Transfer to a specialist. |
| Explicit request for a person or callback | Transfer, even if a service issue is also mentioned. |

Account A is verified with renewal on. B lacks verification. C has an open dispute. D has renewal off. For the exact combinations see [accounts.json](data/accounts.json). Profiles and requests are fictional. No action reaches an external service.

## Reproduce in Python

Use Python 3.12 from the project root. The initial dependency installation requires internet access. In Windows PowerShell run the following commands.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run.py --message "I need my receipt" --account B
```

On macOS or Linux run the following.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python run.py --message "I need my receipt" --account B
```

The custom request is scored in memory. The output shows the proposed account action and the final decision separately. Check `final_reason` to see whether a low score triggered a transfer. A normal run regenerates index.html and all four reports. Change the dashboard in [web/template.html](web/template.html) and the evaluator in [src/lab.py](src/lab.py). The versioned tests pin the original findings. Review any change in those expectations before replacing them.

## Limitations and next experiment

This is a small, deliberately difficult scenario suite. The examples share an authoring process, the costs are assumed and requests are single-turn. Correct routing cannot establish real resolution, customer satisfaction, repeat contact or retention.

Next, test a detector that handles negation, freeze the new policy and evaluate it on fresh, independently labeled multi-intent cases. Keep T34 as a regression test. An eventual LLM adapter could propose the same structured actions and be measured against the same policy.

---

Run `python scripts/figure.py` after rebuilding the report to refresh the chart above.

Justin Gallegos · Synthetic data only
