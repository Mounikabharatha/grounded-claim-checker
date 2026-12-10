"""A small, deterministic checker for claims grounded in a reference text."""

from __future__ import annotations

import re


STOPWORDS = {
    "a", "an", "the", "of", "to", "in", "on", "at", "for", "from",
    "by", "with", "as", "is", "are", "was", "were", "be", "been",
    "being", "may", "can", "could", "should", "would", "will", "must",
    "within", "every", "all", "and", "or", "but", "if", "then", "you",
}
NEGATION_WORDS = {"not", "no", "never", "cannot"}
DURATION_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(days?|weeks?|months?|years?)\b", re.IGNORECASE
)
NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def _split_sentences(text: str) -> list[str]:
    """Split text at sentence punctuation, semicolons, and line breaks."""
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|;\s*|\n+", text) if part.strip()]


def _split_clause_groups(text: str) -> list[list[str]]:
    """Split text into clauses while retaining each sentence's clause group."""
    groups: list[list[str]] = []
    for sentence in _split_sentences(text):
        pieces = re.split(r"\s+\band\b\s+", sentence, flags=re.IGNORECASE)
        clauses = [piece.strip() for piece in pieces if piece.strip()]
        if clauses:
            groups.append(clauses)
    return groups


def _split_clauses(text: str) -> list[str]:
    return [clause for group in _split_clause_groups(text) for clause in group]


def _expand_negation_contractions(text: str) -> str:
    contractions = {
        "can't": "cannot",
        "cannot": "cannot",
        "isn't": "is not",
        "aren't": "are not",
        "wasn't": "was not",
        "weren't": "were not",
        "don't": "do not",
        "doesn't": "does not",
        "didn't": "did not",
        "won't": "will not",
        "wouldn't": "would not",
        "shouldn't": "should not",
        "couldn't": "could not",
    }
    result = text.lower()
    for contraction, expanded in contractions.items():
        result = re.sub(rf"\b{re.escape(contraction)}\b", expanded, result)
    return result


def _stem(token: str) -> str:
    """Apply a deliberately small suffix normalizer (-s, -es, -ed, -ing)."""
    if token in NEGATION_WORDS:
        return token
    # Small equivalence for the natural-language rephrasing in the examples.
    if token in {"need", "needs", "needed", "require", "requires", "required", "requiring"}:
        return "require"

    if len(token) > 5 and token.endswith("ing"):
        stem = token[:-3]
        if len(stem) > 2 and stem[-1] == stem[-2]:
            stem = stem[:-1]
        return stem
    if len(token) > 4 and token.endswith("ed"):
        stem = token[:-2]
        if len(stem) > 2 and stem[-1] == stem[-2]:
            stem = stem[:-1]
        return stem
    if len(token) > 5 and token.endswith(("ches", "shes", "xes", "zes", "sses")):
        return token[:-2]
    if len(token) > 3 and token.endswith("s"):
        return token[:-1]
    return token


def _content_words(text: str) -> set[str]:
    expanded = _expand_negation_contractions(text)
    words = (_stem(token) for token in re.findall(r"[a-z0-9]+", expanded))
    return {word for word in words if word not in STOPWORDS and not word.isdigit()}


def _prefix_form(token: str) -> tuple[str, str | None]:
    normalized = _stem(token)
    for prefix in ("un", "non", "in"):
        if normalized.startswith(prefix) and len(normalized) > len(prefix) + 1:
            return _stem(normalized[len(prefix):]), prefix
    return normalized, None


def _opposite_prefix_mismatches(claim: str, evidence: str) -> list[str]:
    claim_tokens = re.findall(r"[a-z]+", _expand_negation_contractions(claim))
    evidence_tokens = re.findall(r"[a-z]+", _expand_negation_contractions(evidence))
    mismatches: list[str] = []

    for claim_token in claim_tokens:
        claim_base, claim_prefix = _prefix_form(claim_token)
        for evidence_token in evidence_tokens:
            evidence_base, evidence_prefix = _prefix_form(evidence_token)
            if claim_base == evidence_base and (claim_prefix is None) != (evidence_prefix is None):
                mismatches.append(
                    f"opposite prefix ('{claim_token}' vs '{evidence_token}')"
                )

    return sorted(set(mismatches))


def _negated(text: str) -> bool:
    words = set(re.findall(r"[a-z]+", _expand_negation_contractions(text)))
    return bool(words & NEGATION_WORDS)


def _number_mismatches(claim: str, evidence: str) -> list[str]:
    claim_numbers = set(NUMBER_RE.findall(claim))
    evidence_numbers = set(NUMBER_RE.findall(evidence))
    missing_numbers = sorted(claim_numbers - evidence_numbers)

    claim_durations = {
        (value, unit.lower().rstrip("s")) for value, unit in DURATION_RE.findall(claim)
    }
    evidence_durations = {
        (value, unit.lower().rstrip("s")) for value, unit in DURATION_RE.findall(evidence)
    }
    missing_durations = sorted(claim_durations - evidence_durations)

    mismatches = [f"number {number}" for number in missing_numbers]
    mismatches.extend(f"duration {value} {unit}s" for value, unit in missing_durations)
    return mismatches


def check(reference: str, answer: str) -> list[dict[str, str]]:
    """Classify each answer claim against its best-matching reference evidence.

    Verdict thresholds use distinct normalized content words from the claim:
    supported >= 80%, partial >= 35% and < 80%, unsupported < 35%.
    A missing claim number/duration or a negation difference is a hard mismatch.
    """
    # Try clauses first so an exact clause match wins an otherwise equal tie.
    reference_evidence = _split_clauses(reference) + _split_sentences(reference)
    reference_words = [_content_words(evidence) for evidence in reference_evidence]
    results: list[dict[str, str]] = []

    for claim in _split_clauses(answer):
        claim_words = _content_words(claim)

        if not reference_evidence:
            results.append({
                "claim": claim,
                "verdict": "unsupported",
                "evidence": "",
                "reason": "The reference contains no sentences to support this claim.",
            })
            continue

        # Highest shared-word count wins; claim coverage breaks ties. Stable max
        # behavior preserves the first reference sentence for an exact tie.
        scores = []
        for index, evidence_words in enumerate(reference_words):
            overlap = len(claim_words & evidence_words)
            coverage = overlap / len(claim_words) if claim_words else 0.0
            scores.append((overlap, coverage, index))
        best_overlap, coverage, best_index = max(
            scores, key=lambda score: (score[0], score[1])
        )
        evidence = reference_evidence[best_index]

        hard_mismatches = _number_mismatches(claim, evidence)
        if _negated(claim) != _negated(evidence):
            hard_mismatches.append("negation differs from the evidence")
        hard_mismatches.extend(_opposite_prefix_mismatches(claim, evidence))

        # A near-tied candidate may contain a crucial claim word (such as
        # "sale") omitted by the best match and contradict it by polarity.
        if not hard_mismatches and best_overlap >= 2:
            best_words = reference_words[best_index]
            min_alternative_overlap = max(2, best_overlap - 1)
            for candidate_index, candidate in enumerate(reference_evidence):
                if candidate_index == best_index:
                    continue
                candidate_words = reference_words[candidate_index]
                candidate_overlap = len(claim_words & candidate_words)
                if candidate_overlap < min_alternative_overlap:
                    continue
                if not ((claim_words & candidate_words) - best_words):
                    continue

                candidate_mismatches = []
                if _negated(claim) != _negated(candidate):
                    candidate_mismatches.append("negation differs from the evidence")
                candidate_mismatches.extend(
                    _opposite_prefix_mismatches(claim, candidate)
                )
                if candidate_mismatches:
                    hard_mismatches = candidate_mismatches
                    evidence = candidate
                    break

        if hard_mismatches:
            verdict = "unsupported"
            reason = "Hard mismatch: " + "; ".join(hard_mismatches) + "."
        elif coverage >= 0.80:
            verdict = "supported"
            reason = f"{coverage:.0%} of the claim's content words appear in the evidence."
        elif coverage >= 0.35:
            verdict = "partial"
            reason = (
                f"{coverage:.0%} of the claim's content words appear in the evidence; "
                "some details are not stated there."
            )
        else:
            verdict = "unsupported"
            reason = f"Only {coverage:.0%} of the claim's content words appear in the evidence."

        results.append({
            "claim": claim,
            "verdict": verdict,
            "evidence": evidence,
            "reason": reason,
        })

    return results
