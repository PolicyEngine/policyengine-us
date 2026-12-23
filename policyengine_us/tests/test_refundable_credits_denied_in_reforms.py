"""Every reform that rewrites the federal refundable credit total keeps the denied part out.

income_tax_refundable_credits subtracts
refundable_credits_denied_by_immigration_status. A structural reform that adds
its own credit replaces the whole variable, so its formula must subtract the
denied part too. A reform that stops paying a credit takes it off
gov.irs.credits.refundable, which the denied part and every total read, so
two reforms applied together agree on what a filer is paid.
"""

import ast
from pathlib import Path

import pytest

from policyengine_us import Simulation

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


def calculations(total):
    """The variables a class asks an entity for, as in tax_unit("name", period)."""
    return {
        call.args[0].value
        for call in ast.walk(total)
        if isinstance(call, ast.Call)
        and isinstance(call.func, ast.Name)
        and call.func.id == "tax_unit"
        and isinstance(call.args[0], ast.Constant)
    }


def test_reforms_are_found():
    assert len(FILES) >= 6


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_reform_reads_the_denied_part(path):
    for total in replacements(path):
        assert DENIED in calculations(total), (
            f"{path.name} replaces {TOTAL}. Subtract {DENIED} there."
        )


def test_reforms_applied_together_agree_on_the_credits_paid():
    """The Economic Dignity reform ends the EITC. The conversion reform, applied
    later, replaces the total, and two others add to the list in between."""
    tlaib = "gov.contrib.congress.tlaib.economic_dignity_for_all_agenda"
    conversion = "gov.contrib.refundable_credit_conversion"
    years = "2026-01-01.2035-12-31"
    simulation = Simulation(
        situation={
            "people": {
                "filer": {
                    "age": {2026: 30},
                    "employment_income": {2026: 8_000},
                    "immigration_status": {2026: "TPS"},
                }
            }
        },
        reform={
            f"{tlaib}.end_child_poverty_act.in_effect": {years: True},
            "gov.contrib.congress.golden.fisc_act.in_effect": {years: True},
            "gov.contrib.congress.hawley.awra.in_effect": {years: True},
            f"{conversion}.in_effect": {years: True},
            f"{conversion}.credit.use_taxpayer_credit": {years: True},
            f"{conversion}.credit.per_taxpayer": {years: 300},
        },
    )
    paid = simulation.tax_benefit_system.parameters("2026-01-01").gov.irs.credits
    assert set(paid.refundable) >= {
        "ecpa_filer_credit",
        "ecpa_adult_dependent_credit",
        "family_income_supplement_credit",
        "american_worker_tax_rebate",
    }
    assert not {"eitc", "refundable_ctc"} & set(paid.refundable)
    amounts = {
        name: simulation.calculate(name, 2026)[0]
        for name in ("eitc", "ecpa_filer_credit", "flat_refundable_credit", DENIED)
    }
    # The EITC still exists, for state credits that read it, but no one is paid it.
    assert amounts.pop("eitc") > 0
    assert amounts == {
        "ecpa_filer_credit": 700,
        "flat_refundable_credit": 300,
        DENIED: 0,
    }
    assert simulation.calculate(TOTAL, 2026)[0] == 1_000
