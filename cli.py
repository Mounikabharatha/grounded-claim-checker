"""Command-line interface for the grounded-claim checker."""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

from checker import check


def render_table(rows: list[dict[str, str]]) -> str:
    headers = ("Claim", "Verdict", "Evidence", "Reason")
    widths = (38, 13, 48, 42)

    def wrap(value: str, width: int) -> list[str]:
        return textwrap.wrap(value, width=width) or [""]

    wrapped_rows = [
        [wrap(row.get(key, ""), width) for key, width in zip(
            ("claim", "verdict", "evidence", "reason"), widths
        )]
        for row in rows
    ]

    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    output = [border]
    output.append("| " + " | ".join(
        header.ljust(width) for header, width in zip(headers, widths)
    ) + " |")
    output.append(border)

    for cells in wrapped_rows:
        height = max(len(cell) for cell in cells)
        for line_index in range(height):
            line_cells = [
                (cell[line_index] if line_index < len(cell) else "").ljust(width)
                for cell, width in zip(cells, widths)
            ]
            output.append("| " + " | ".join(line_cells) + " |")
        output.append(border)

    return "\n".join(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Check answer claims against a reference text.")
    parser.add_argument("--reference", required=True, type=Path, help="Path to the reference text")
    parser.add_argument("--answer", required=True, type=Path, help="Path to the answer text")
    args = parser.parse_args()

    try:
        reference = args.reference.read_text(encoding="utf-8")
        answer = args.answer.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        missing_path = error.filename or "input file"
        print(f"error: file not found: {missing_path}", file=sys.stderr)
        raise SystemExit(1) from None
    print(render_table(check(reference, answer)))


if __name__ == "__main__":
    main()
