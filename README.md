# Grounded claim checker

## Quick start

Requires Python 3.9+. The project uses the standard library; `pytest` is its only additional dependency.

```sh
git clone https://github.com/Mounikabharatha/grounded-claim-checker
cd grounded-claim-checker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
python3 cli.py --reference examples/policy.txt --answer examples/answer_supported.txt
```

## What it does

The checker splits an answer into claims and compares each claim with a policy reference. It returns a `supported`, `partial`, or `unsupported` verdict with an evidence passage and a short reason.

## Project layout

- `.gitignore` — excludes Python caches and virtual environments.
- `README.md` — usage, examples, and known limitations.
- `checker.py` — claim splitting, matching, and verdict rules.
- `cli.py` — command-line interface and readable result table.
- `pytest.ini` — configures imports for `pytest`.
- `requirements.txt` — the `pytest` test dependency.
- `examples/policy.txt` — refund and return policy used by the examples.
- `examples/answer_supported.txt` — two supported claims.
- `examples/answer_unsupported.txt` — unsupported claims.
- `examples/answer_partial.txt` — a partial claim and a supported claim.
- `examples/answer_off_topic.txt` — an off-topic answer.
- `tests/test_checker.py` — example verdicts and checker behavior tests.
- `tests/test_known_failures.py` — a documented paraphrase limitation.

## Examples

| Answer file | Verdicts |
|---|---|
| `examples/answer_supported.txt` | supported, supported |
| `examples/answer_unsupported.txt` | unsupported, unsupported |
| `examples/answer_partial.txt` | partial, supported |
| `examples/answer_off_topic.txt` | unsupported |

Sample CLI output for `answer_supported.txt`:

```text
+----------------------------------------+---------------+--------------------------------------------------+--------------------------------------------+
| Claim                                  | Verdict       | Evidence                                         | Reason                                     |
+----------------------------------------+---------------+--------------------------------------------------+--------------------------------------------+
| Unopened items can be returned within  | supported     | Customers may return unopened items within 30    | 100% of the claim's content words appear   |
| 30 days of purchase.                   |               | days of purchase.                                | in the evidence.                           |
+----------------------------------------+---------------+--------------------------------------------------+--------------------------------------------+
| You need a receipt for every return.   | supported     | A receipt is required for every return.          | 100% of the claim's content words appear   |
|                                        |               |                                                  |                                            |
+----------------------------------------+---------------+--------------------------------------------------+--------------------------------------------+
```

## How verdicts work

The checker splits both the reference and answer at sentence boundaries, semicolons, and standalone “and”. It normalizes words to lowercase, strips punctuation, and applies simple suffix rules for `-s`, `-es`, `-ed`, and `-ing`. A small `need`/`require` equivalence supports the rephrased receipt example. Stopwords are excluded from the distinct content-word overlap score.

Evidence candidates include the reference clauses first and then the full original sentences. The candidate with the most shared content words wins; claim coverage breaks ties, so an exact clause match wins an otherwise equal tie. A claim is supported at 80% coverage or more, partial at 35% to below 80%, and unsupported below 35%. Any claim number missing from the selected evidence, an unmatched numeric duration, a negation difference, or an opposite `un-`, `non-`, or `in-` prefix makes the claim unsupported.

## Where it gets it wrong

| Case | Checker says | Correct verdict | Notes |
|---|---|---|---|
| “Opened items” against the policy’s “unopened items” | Unsupported | Unsupported | This was previously marked supported at 83% overlap. The opposite-prefix hard-mismatch check catches it. |
| “You can bring back unused products within a month if you have proof of purchase.” | Unsupported | Supported | The lexical matcher misses paraphrases such as “bring back” for “return” and “a month” for “30 days.” `tests/test_known_failures.py` records this limitation. |
| “Sale items cannot be exchanged for store credit.” | Partial | Arguably unsupported | Shared words raise the overlap score, but the policy says nothing about exchanges or store credit. |
| “Sale items can be returned within 30 days” and “Unopened sale items can be returned within 30 days” | Unsupported | Unsupported | Manual testing found that the 30-day sentence could outweigh the sale-items prohibition. A near-tied contradictory candidate now overrides support. |
| “Refunds are issued as store credit.” | Partial | Unsupported | This contradicts the stated refund method, but the checker treats the added detail as missing evidence. |
| “Refunds go back to your original payment method.” | Partial | Supported | The checker misses the paraphrase “go back” for “issued”. |
| “Unopened items can be returned within 30 days, but they need a receipt.” | Partial | Supported | The checker does not split on “but”, so it compares both claims together. |
| “Our store is open from 9am to 5pm.” | Unsupported | Unsupported | The verdict is right because the claim is off-topic, but the prefix check can mistake “open” for “unopened”; the unmatched numbers also affect the reason. |

## What I'd change with more time

I would separate “contradicted” from “not mentioned” so a conflict is distinct from missing evidence, then use a small NLI (entailment) model to handle paraphrases while keeping the evidence sentence visible.
