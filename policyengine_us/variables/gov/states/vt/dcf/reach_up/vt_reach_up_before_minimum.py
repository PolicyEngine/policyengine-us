from fractions import Fraction

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.deductions.vt_reach_up_dependent_care_deduction import (
    claimed_care_cents,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_countable_unearned_income import (
    _annual_unearned_cents,
    _cents,
    _whole_cents,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


def _annual_needs_cents(spm_unit, period, p):
    allowances = (
        "vt_reach_up_basic_needs_allowance",
        "vt_reach_up_housing_allowance",
        "vt_reach_up_special_housing_allowance",
    )
    if any(
        has_input_for_period(spm_unit.simulation, name, period) for name in allowances
    ):
        return (
            _cents(spm_unit("vt_reach_up_basic_needs_allowance", period))
            * MONTHS_IN_YEAR
            + _cents(spm_unit("vt_reach_up_housing_allowance", period)) * MONTHS_IN_YEAR
            + _cents(spm_unit("vt_reach_up_special_housing_allowance", period))
            * MONTHS_IN_YEAR
        )

    year = period.this_year
    person = spm_unit.members
    costs = spm_unit.sum(_whole_cents(person("pre_subsidy_rent", year)))
    costs += spm_unit.sum(_whole_cents(person("real_estate_taxes", year)))
    for source in (
        "homeowners_association_fees",
        "mortgage_payments",
        "homeowners_insurance",
    ):
        costs += _whole_cents(spm_unit(source, year))

    county = spm_unit.household("county", year)
    limit = where(
        county == County.CHITTENDEN_COUNTY_VT,
        p.housing.chittenden,
        p.housing.non_chittenden,
    )
    housing = limit * 100 * MONTHS_IN_YEAR
    special = min_(max_(costs - housing, 0), p.special_housing * 100 * MONTHS_IN_YEAR)
    basic = _whole_cents(spm_unit("vt_reach_up_basic_needs_allowance", period))
    return basic * MONTHS_IN_YEAR + min_(costs, housing) + special


def _annual_earned_cents(spm_unit, period, parameters):
    simulation = spm_unit.simulation
    if has_input_for_period(simulation, "vt_reach_up_countable_earned_income", period):
        return (
            _cents(spm_unit("vt_reach_up_countable_earned_income", period))
            * MONTHS_IN_YEAR
        )

    person = spm_unit.members
    earnings = _whole_cents(
        person("vt_reach_up_countable_earned_income_person", period)
    )
    if has_input_for_period(simulation, "vt_reach_up_dependent_care_deduction", period):
        care = (
            _cents(spm_unit("vt_reach_up_dependent_care_deduction", period))
            * MONTHS_IN_YEAR
        )
    else:
        p = parameters(period).gov.states.vt.dcf.reach_up.income.deductions
        participants = spm_unit.sum(person("is_tax_unit_head_or_spouse", period))
        expenses = spm_unit.sum(_whole_cents(person("care_expenses", period.this_year)))
        care = min_(expenses, participants * p.dependent_care * 100 * MONTHS_IN_YEAR)
        entered, claimed = claimed_care_cents(spm_unit, period, p.dependent_care)
        care = where(entered, claimed * MONTHS_IN_YEAR, care)
    return max_(spm_unit.sum(earnings) * MONTHS_IN_YEAR - care, 0)


def _grant(spm_unit, period, parameters):
    simulation = spm_unit.simulation
    if has_input_for_period(simulation, "vt_reach_up_payment_standard", period):
        scale = 1
        standard = (
            _cents(spm_unit("vt_reach_up_payment_standard", period)) * MONTHS_IN_YEAR
        )
    else:
        p = parameters(period).gov.states.vt.dcf.reach_up.allowance
        needs = _annual_needs_cents(spm_unit, period, p)
        # Use the decimal ratio so both 0.496 and more precise reforms stay exact.
        factor = Fraction(str(p.ratable_reduction))
        scale = factor.denominator
        standard = needs * factor.numerator

    if has_input_for_period(simulation, "vt_reach_up_countable_income", period):
        income = (
            _cents(spm_unit("vt_reach_up_countable_income", period)) * MONTHS_IN_YEAR
        )
    else:
        earned = _annual_earned_cents(spm_unit, period, parameters)
        if has_input_for_period(
            simulation, "vt_reach_up_countable_unearned_income", period
        ):
            unearned = (
                _cents(spm_unit("vt_reach_up_countable_unearned_income", period))
                * MONTHS_IN_YEAR
            )
        else:
            unearned = _annual_unearned_cents(spm_unit, period, parameters)
        income = earned + unearned
    grant = standard - max_(income, 0) * scale
    return max_(grant, 0) / (100 * scale * MONTHS_IN_YEAR)


class vt_reach_up_before_minimum(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vermont Reach Up grant before the payment minimum"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://legislature.vermont.gov/statutes/fullchapter/33/011",
        # PDF pages 56-57, Rule 2242.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        # PDF pages 1, 43, 47.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B20-02.pdf#page=43",
    )
    defined_for = "vt_reach_up_eligible"

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("vt_reach_up_payment_standard", period)
        countable_income = spm_unit("vt_reach_up_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2019_06_01(spm_unit, period, parameters):
        return _grant(spm_unit, period, parameters)

    def formula_2020_02_01(spm_unit, period, parameters):
        return np.floor(_grant(spm_unit, period, parameters))
