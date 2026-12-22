"""Every reform that rewrites the federal refundable credit total keeps the denied part out.

income_tax_refundable_credits subtracts
refundable_credits_denied_by_immigration_status. A structural reform that adds
its own credit replaces the whole variable, so it must subtract it too, or stop
the denied credits another way.
"""

from pathlib import Path

import pytest

REFORMS = Path(__file__).parent.parent / "reforms"
TOTAL = "class income_tax_refundable_credits(Variable):"
RULE = (
    "refundable_credits_denied_by_immigration_status",
    "refund_requires_qualified_status",
)
FILES = sorted(p for p in REFORMS.rglob("*.py") if TOTAL in p.read_text("utf-8"))


def test_reforms_are_found():
    assert len(FILES) >= 7


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_reform_keeps_the_rule(path):
    text = path.read_text("utf-8")
    assert any(name in text for name in RULE), (
        f"{path.name} replaces income_tax_refundable_credits. Subtract {RULE[0]} there."
    )
