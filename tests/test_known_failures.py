from pathlib import Path

from checker import check


ROOT = Path(__file__).resolve().parents[1]
POLICY = (ROOT / "examples" / "policy.txt").read_text(encoding="utf-8")


def test_paraphrase_known_limitation() -> None:
    answer = "You can bring back unused products within a month if you have proof of purchase."
    result = check(POLICY, answer)[0]

    # Correct semantic verdict is supported; this documents the current lexical miss.
    assert result["verdict"] == "unsupported"
