"""Reforms and entries with which the comparison doesn't need the allowed share."""

from pathlib import Path

import numpy as np
import policyengine_us
from policyengine_core.reforms import Reform

from policyengine_us import Simulation
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.tax.income.credits.eitc.refundability_calculation.de_claims_refundable_eitc import (
    TAXES,
    WAY_TO_SHARE,
)

SHARE = "de_itemized_deductions_allowed_share"
WITH_REFUNDABLE = "de_income_tax_if_claiming_refundable_eitc"
WITH_NON_REFUNDABLE = "de_income_tax_if_claiming_non_refundable_eitc"


def simulate(reform=None, **entries):
    entries = {name: {2026: value} for name, value in entries.items()}
    return Simulation(
        situation={
            "people": {"filer": {"age": {2026: 40}}},
            "tax_units": {"unit": {"members": ["filer"], **entries}},
            "households": {"home": {"members": ["filer"], "state_code": {2026: "DE"}}},
        },
        **({} if reform is None else {"reform": reform}),
    )


def share_by_claim():
    class de_itemized_deductions_allowed_share(Variable):
        def formula(tax_unit, period, parameters):
            return where(tax_unit("de_claims_refundable_eitc", period), 0, 1)

    class reform(Reform):
        def apply(self):
            self.update_variable(de_itemized_deductions_allowed_share)

    return reform


def tax_for_all_years():
    class de_income_tax_if_claiming_refundable_eitc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Delaware tax liability if claiming refundable Delaware EITC"
        definition_period = ETERNITY
        default_value = 500

    class reform(Reform):
        def apply(self):
            self.replace_variable(de_income_tax_if_claiming_refundable_eitc)

    return reform


def tax_before_refundable_credits_for_all_years():
    class de_income_tax_before_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        label = "Delaware income tax before refundable credits"
        definition_period = ETERNITY
        default_value = 501

    class reform(Reform):
        def apply(self):
            self.replace_variable(de_income_tax_before_refundable_credits)

    return reform


def test_reform_can_make_the_share_depend_on_the_claim():
    # Without income, the other tax is zero.
    simulation = simulate(share_by_claim(), **{WITH_REFUNDABLE: 500})
    assert simulation.calculate("de_claims_refundable_eitc", 2026).tolist() == [False]


def test_reform_can_supply_a_tax_for_all_years():
    simulation = simulate(tax_for_all_years(), **{WITH_NON_REFUNDABLE: 501})
    assert simulation.calculate("de_claims_refundable_eitc", 2026).tolist() == [True]


def test_entered_income_tax_leaves_the_share_alone():
    simulation = simulate(de_income_tax=501, **{WITH_REFUNDABLE: 500})
    assert simulation.calculate("de_claims_refundable_eitc", 2026).tolist() == [True]
    assert not simulation.get_holder(SHARE).get_known_periods()


def test_entered_tax_before_refundable_credits_leaves_the_share_alone():
    simulation = simulate(
        de_income_tax_before_refundable_credits=501, de_refundable_credits=0
    )
    assert simulation.calculate("de_claims_refundable_eitc", 2026).tolist() == [False]
    assert not simulation.get_holder(SHARE).get_known_periods()


def test_entered_joint_and_separate_taxes_leave_the_share_alone():
    simulation = simulate(
        de_income_tax_before_refundable_credits_joint=501,
        de_income_tax_before_refundable_credits_separate=501,
        de_refundable_credits=0,
    )
    assert simulation.calculate("de_claims_refundable_eitc", 2026).tolist() == [False]
    assert not simulation.get_holder(SHARE).get_known_periods()


def test_reform_can_supply_the_tax_before_refundable_credits_for_all_years():
    # Without income, neither credit changes the tax.
    simulation = simulate(tax_before_refundable_credits_for_all_years())
    assert simulation.calculate("de_claims_refundable_eitc", 2026).tolist() == [False]


def test_each_result_on_the_way_to_the_share_reads_the_next_one():
    # An entry can make the share unnecessary only if it cuts every way from the
    # taxes to the share, so also this one. That holds while the way is whole.
    folder = Path(policyengine_us.__file__).parent / "variables/gov/states/de/tax"
    source = {path.stem: path.read_text() for path in folder.rglob("de_*.py")}
    assert WAY_TO_SHARE[-1] == SHARE
    for tax in TAXES:
        assert f'.calculate("{WAY_TO_SHARE[0]}", period)' in source[tax]
    for name, read in zip(WAY_TO_SHARE, WAY_TO_SHARE[1:]):
        assert f'"{read}"' in source[name], f"{name} no longer reads {read}"


def test_read_only_itemizing_branch_can_compare_the_credits():
    branch = simulate().get_branch("itemizing")
    branch.make_read_only()
    assert branch.calculate("de_claims_refundable_eitc", 2026).tolist() == [False]
