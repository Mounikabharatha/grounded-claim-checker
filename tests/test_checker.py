from pathlib import Path

import pytest
import subprocess
import sys

from checker import check


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def load_text(name: str) -> str:
    return (EXAMPLES / name).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("answer_file", "expected_verdicts"),
    [
        ("answer_supported.txt", ["supported", "supported"]),
        ("answer_unsupported.txt", ["unsupported", "unsupported"]),
        ("answer_partial.txt", ["partial", "supported"]),
        ("answer_off_topic.txt", ["unsupported"]),
    ],
)
def test_example_claim_verdicts(answer_file: str, expected_verdicts: list[str]) -> None:
    claims = check(load_text("policy.txt"), load_text(answer_file))
    assert [claim["verdict"] for claim in claims] == expected_verdicts


def test_splits_compound_claims_on_and_and_semicolon() -> None:
    answer = (
        "Customers may return unopened items within 30 days of purchase and "
        "a receipt is required for every return; Original shipping fees are not refunded."
    )
    claims = check(load_text("policy.txt"), answer)
    assert [claim["verdict"] for claim in claims] == [
        "supported", "supported", "supported"
    ]


def test_negation_mismatch_is_unsupported() -> None:
    claims = check(
        load_text("policy.txt"),
        "Shipping fees are refunded.",
    )
    assert len(claims) == 1
    assert claims[0]["verdict"] == "unsupported"
    assert claims[0]["evidence"] == "Original shipping fees are not refunded."
    assert "negation differs" in claims[0]["reason"]


def test_suffix_normalization_matches_returned_to_return() -> None:
    claims = check(
        load_text("policy.txt"),
        "Unopened items are returned within 30 days of purchase.",
    )
    assert claims[0]["verdict"] == "supported"


def test_opposite_prefix_mismatch_is_unsupported() -> None:
    claims = check(
        load_text("policy.txt"),
        "Customers may return opened items within 30 days of purchase.",
    )
    assert len(claims) == 1
    assert claims[0]["verdict"] == "unsupported"
    assert "opposite prefix" in claims[0]["reason"]


def test_policy_supports_each_of_its_own_clauses() -> None:
    claims = check(load_text("policy.txt"), load_text("policy.txt"))
    assert claims
    assert all(claim["verdict"] == "supported" for claim in claims)


def test_cross_clause_conflict_uses_full_reference_sentence_as_evidence() -> None:
    claims = check(
        load_text("policy.txt"),
        "Sale items may be returned for a full refund.",
    )
    assert len(claims) == 1
    assert claims[0]["verdict"] == "unsupported"
    assert claims[0]["evidence"] == "Sale items are final sale and cannot be returned."


def test_sale_items_cannot_be_returned_is_supported() -> None:
    claims = check(load_text("policy.txt"), "Sale items cannot be returned.")
    assert len(claims) == 1
    assert claims[0]["verdict"] == "supported"


@pytest.mark.parametrize(
    "claim",
    [
        "Sale items can be returned within 30 days.",
        "Unopened sale items can be returned within 30 days.",
    ],
)
def test_near_tied_sale_contradiction_beats_support(claim: str) -> None:
    claims = check(load_text("policy.txt"), claim)
    assert len(claims) == 1
    assert claims[0]["verdict"] == "unsupported"
    assert claims[0]["evidence"] == "Sale items are final sale and cannot be returned."
    assert claims[0]["reason"] == "Hard mismatch: negation differs from the evidence."


def test_cli_missing_file_prints_one_line_error_and_exits_one() -> None:
    missing = ROOT / "examples" / "does-not-exist.txt"
    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "cli.py"),
            "--reference",
            str(missing),
            "--answer",
            str(EXAMPLES / "answer_supported.txt"),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 1
    assert completed.stdout == ""
    assert completed.stderr == f"error: file not found: {missing}\n"
