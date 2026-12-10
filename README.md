# Grounded claim checker

A small standard-library Python checker that compares answer claims with a reference policy. It is a transparent lexical baseline, not a semantic entailment model.

## Setup and run

Requires Python 3.9+. The project uses the standard library; `pytest` is the only additional dependency.

Clone the repository and enter its directory:

```sh
git clone https://github.com/Mounikabharatha/grounded-claim-checker.git
cd grounded-claim-checker
```

Install the test dependency:

```sh
pip install -r requirements.txt
```

Run the tests:

```sh
pytest
```

Run the CLI:

```sh
python cli.py --reference examples/policy.txt --answer examples/answer_supported.txt
```

Example CLI output:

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

The best evidence clause is the one with the most shared content words; coverage breaks ties. A claim is supported at 80% coverage or more, partial at 35% to below 80%, and unsupported below 35%. Any claim number missing from the selected evidence clause, an unmatched numeric duration, a negation difference, or an opposite `un-`, `non-`, or `in-` prefix makes the claim unsupported. When splitting a sentence separates a subject from its negated predicate, the checker also checks for a claim that combines terms from both clauses.

## Where it gets it wrong

| Case | Checker says | Correct verdict | Notes |
|---|---|---|---|
| “Opened items” against the policy’s “unopened items” | Unsupported | Unsupported | This was previously marked supported at 83% overlap. I added an opposite-prefix hard-mismatch check. |
| “You can bring back unused products within a month if you have proof of purchase.” | Unsupported | Supported | The lexical matcher misses paraphrases such as “bring back” for “return” and “a month” for “30 days.” `tests/test_known_failures.py` records this known limitation. |
| “Sale items cannot be exchanged for store credit.” | Partial | Arguably unsupported | Shared words raise the overlap score, but the policy says nothing about exchanges or store credit. |

Word overlap can confuse shared vocabulary with shared meaning, and the negation check does not understand scope. With more time, I would improve paraphrase handling and distinguish missing evidence from a claim that is contradicted by policy.
