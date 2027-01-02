from policyengine_core.holders.helpers import get_stored_input

from policyengine_us.model_api import *


class co_ptc_part_year_resident(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Colorado rebate claimant lived in Colorado for only part of the year"
    documentation = (
        "From 2025, report part-year residence on the joint or individual claim. "
        "Unverified residence for the disability credit does not establish it."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.CO
    reference = (
        # C.R.S. 39-31-101(1), full-year residence.
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=1",
        "https://tax.colorado.gov/sites/default/files/documents/Book104PTC_2025.pdf#page=3",
    )


def _entered_credit_payable(tax_unit, period, dac):
    # Both final formulas depend on the rebate. Read only entered arrays,
    # never calculated values that happen to be cached for this period.
    branch = tax_unit.simulation.branch_name
    credit = get_stored_input(tax_unit.get_holder("co_dac"), period, branch)
    if credit is not None:
        return credit > 0

    eligibility = get_stored_input(
        tax_unit.get_holder("co_dac_eligible"), period, branch
    )
    if eligibility is None:
        return False
    agi = tax_unit("adjusted_gross_income", period)
    amount = where(
        tax_unit("tax_unit_is_joint", period),
        dac.amount.joint.calc(agi, right=True),
        dac.amount.non_joint.calc(agi, right=True),
    )
    return eligibility & (amount > 0)


def _meets_demographic_and_income_tests(tax_unit, period, parameters):
    p = parameters(period).gov.states.co.tax.property.ptc_rebate
    person = tax_unit.members
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    age = person("age", period)
    senior = age >= p.age_threshold
    surviving_spouse = person("is_surviving_spouse", period) & (
        age >= p.surviving_spouse_age_threshold
    )
    # Disability qualifies any age before 2025, C.R.S. 39-31-101(1)(c)(I).
    disabled = (
        person("is_permanently_and_totally_disabled", period) & p.disability_eligible
    )
    demographic_eligible = tax_unit.any(
        head_or_spouse & (senior | surviving_spouse | disabled)
    )
    # Spouses file one joint claim and face the spouses income limit.
    married = tax_unit("tax_unit_married", period)
    income_limit = where(married, p.income_limit.spouses, p.income_limit.individual)
    income = tax_unit("co_ptc_rebate_income", period)
    # Income must be less than the limit, C.R.S. 39-31-101(3)(b).
    # Candidate: us-co:ptc-rebate-income-limit-boundary until registered.
    return demographic_eligible & (income < income_limit)


class co_ptc_rebate_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Colorado Property Tax/Rent/Heat Rebate"
    definition_period = YEAR
    reference = (
        "https://leg.colorado.gov/laws/session-laws/HB24-1268/475/download#page=8",
        # PDF pages 1-2, C.R.S. 39-31-101(1)
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=1",
        "https://colorado.public.law/statutes/crs_39-31-101",
        "https://tax.colorado.gov/sites/default/files/documents/Book104PTC_2025.pdf#page=3",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        return _meets_demographic_and_income_tests(tax_unit, period, parameters)

    def formula_2025(tax_unit, period, parameters):
        eligible = _meets_demographic_and_income_tests(tax_unit, period, parameters)
        eligible = eligible & ~tax_unit("co_ptc_part_year_resident", period)
        # C.R.S. 39-31-104.5(6): an elected credit replaces both grants.
        dac = parameters(period).gov.states.co.tax.income.credits.disability_assistance
        if not dac.in_effect:
            return eligible
        payable = tax_unit(
            "co_dac_eligible_before_rebate", period
        ) | _entered_credit_payable(tax_unit, period, dac)
        effective_election = tax_unit("co_dac_elected", period) & payable
        return eligible & ~effective_election
