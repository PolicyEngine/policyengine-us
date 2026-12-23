"""Every reform that rewrites the federal refundable credit total keeps the denied part out.

income_tax_refundable_credits subtracts
refundable_credits_denied_by_immigration_status. A structural reform that adds
its own credit replaces the whole variable, so its formula must subtract the
denied part too. A reform that stops paying a credit takes it off
gov.irs.credits.refundable, which the denied part and every total read, so
two reforms applied together agree on what a filer is paid.
"""

import ast
import importlib
from pathlib import Path

import pytest

from policyengine_us import Simulation
from policyengine_us.reforms.congress.golden.fisc_act import fisc_act
from policyengine_us.reforms.congress.hawley.awra.american_worker_rebate_act import (
    american_worker_rebate_act,
)
from policyengine_us.reforms.congress.tlaib.economic_dignity_for_all_agenda.edaa_end_child_poverty_act import (
    end_child_poverty_act as economic_dignity,
)
from policyengine_us.reforms.congress.tlaib.end_child_poverty_act import (
    end_child_poverty_act,
)
from policyengine_us.system import system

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


def filer(immigration_status, year, **inputs):
    """A filer of 30 who earns less than the standard deduction, so owes no tax."""
    inputs = {
        "age": 30,
        "employment_income": 8_000,
        "immigration_status": immigration_status,
        **inputs,
    }
    return {name: {year: value} for name, value in inputs.items()}


@pytest.mark.parametrize("path", FILES, ids=lambda path: path.stem)
def test_reform_subtracts_the_denied_part_once(path):
    """Two filers who differ only in status differ by the denied part. The year
    is the one after the rule starts."""
    module = path.relative_to(REFORMS.parent.parent).with_suffix("").parts
    reform = getattr(importlib.import_module(".".join(module)), path.stem)
    simulation = Simulation(
        tax_benefit_system=reform(system),
        situation={
            "people": {
                "citizen": filer("CITIZEN", 2027),
                "not_qualified": filer("TPS", 2027),
            },
            "tax_units": {
                name: {
                    "members": [name],
                    # The US refunds 40% of it: $1,000.
                    "american_opportunity_credit": {2027: 2_500},
                }
                for name in ("citizen", "not_qualified")
            },
        },
    )
    citizen, not_qualified = simulation.calculate(TOTAL, 2027)
    denied = simulation.calculate(DENIED, 2027)
    assert denied[0] == 0
    assert denied[1] >= 1_000
    assert citizen - not_qualified == pytest.approx(denied[1], abs=0.01)


@pytest.mark.parametrize(
    "reform, credit, replaced, years",
    [
        (
            fisc_act,
            "family_income_supplement_credit",
            ["refundable_ctc"],
            range(2026, 2036),
        ),
        (
            american_worker_rebate_act,
            "american_worker_tax_rebate",
            [],
            range(2024, 2036),
        ),
    ],
    ids=["fisc_act", "american_worker_rebate_act"],
)
def test_reform_adds_its_credit_to_the_list_in_force(reform, credit, replaced, years):
    """In every year the list is the one in force. In the years the reform pays
    its credit, that goes on the list and any credit it replaces comes off. That
    holds before and after another reform's change."""

    def refundable(tax_benefit_system, year):
        return tax_benefit_system.parameters.gov.irs.credits.refundable(f"{year}-01-01")

    def changed_by_reform(credits, year):
        if year not in years:
            return credits
        return [*(name for name in credits if name not in replaced), credit]

    alone = reform(system)
    changed = economic_dignity(system)
    after = reform(changed)
    before = economic_dignity(alone)
    for year in range(2013, 2046):
        expected = changed_by_reform(refundable(system, year), year)
        assert refundable(alone, year) == expected, year
        expected = sorted(changed_by_reform(refundable(changed, year), year))
        assert sorted(refundable(after, year)) == expected, year
        assert sorted(refundable(before, year)) == expected, year


def test_a_replacement_credit_is_still_a_reason_to_file():
    """Economic Dignity pays its own credit whatever the filer's status, so the
    rule doesn't take away a reason to file. Under current law it does."""
    situation = {"people": {"filer": filer("TPS", 2026)}}
    assert not Simulation(situation=situation).calculate("tax_unit_is_filer", 2026)[0]
    simulation = Simulation(
        situation=situation, tax_benefit_system=economic_dignity(system)
    )
    assert simulation.calculate(TOTAL, 2026)[0] == 700
    assert simulation.calculate("tax_unit_is_filer", 2026)[0]


def test_both_versions_of_the_end_child_poverty_act_count_its_credit_once():
    simulation = Simulation(
        situation={"people": {"filer": filer("CITIZEN", 2026)}},
        tax_benefit_system=economic_dignity(end_child_poverty_act(system)),
    )
    paid = simulation.calculate("ecpa_filer_credit", 2026)[0]
    assert paid > 0
    assert simulation.calculate(TOTAL, 2026)[0] == paid


def test_reforms_applied_together_agree_on_the_credits_paid():
    """The Economic Dignity reform ends the EITC. The conversion reform, applied
    later, replaces the total, and two others add to the list in between."""
    tlaib = "gov.contrib.congress.tlaib.economic_dignity_for_all_agenda"
    conversion = "gov.contrib.refundable_credit_conversion"
    years = "2026-01-01.2035-12-31"
    simulation = Simulation(
        situation={
            "people": {"filer": filer("TPS", 2026)},
            "tax_units": {
                "tax_unit": {
                    "members": ["filer"],
                    # The US refunds 40% of it: $400.
                    "american_opportunity_credit": {2026: 1_000},
                }
            },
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
        # Only the American Opportunity credit, which the rule still covers.
        DENIED: 400,
    }
    assert simulation.calculate(TOTAL, 2026)[0] == 1_000
    assert simulation.calculate("tax_unit_is_filer", 2026)[0]
