"""Every reform that rewrites the federal refundable credit total keeps the denied part out.

income_tax_refundable_credits subtracts
refundable_credits_denied_by_immigration_status. A structural reform that adds
its own credit replaces the whole variable, so its formula must subtract the
denied part too.
"""

import ast
from pathlib import Path

import pytest

REFORMS = Path(__file__).parent.parent / "reforms"
TOTAL = "income_tax_refundable_credits"
DENIED = "refundable_credits_denied_by_immigration_status"


def replacements(path):
    """The classes in a file that replace the refundable total."""
    return [
        node
        for node in ast.walk(ast.parse(path.read_text("utf-8")))
        if isinstance(node, ast.ClassDef) and node.name == TOTAL
    ]


FILES = sorted(
    path
    for path in REFORMS.rglob("*.py")
    if TOTAL in path.read_text("utf-8") and replacements(path)
)


def test_reforms_are_found():
    assert len(FILES) >= 7


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_reform_reads_the_denied_part(path):
    for total in replacements(path):
        texts = {
            node.value
            for node in ast.walk(total)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)
        }
        assert DENIED in texts, (
            f"{path.name} replaces {TOTAL}. Subtract {DENIED} there."
        )
