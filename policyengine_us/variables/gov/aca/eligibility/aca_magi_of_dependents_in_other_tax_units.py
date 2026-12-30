from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_external_claimed_sum,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
)


class aca_magi_of_dependents_in_other_tax_units(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Signed MAGI of required filers claimed from other tax units for the premium tax credit"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-26/section-1.36B-1#p-1.36B-1(e)(1)"

    # The test of who has to file starts with the 2015 parameters.
    def formula_2015(tax_unit, period, parameters):
        claims = tax_unit("aca_dependents_in_other_tax_units", period) > 0
        if not claims.any():
            return tax_unit.empty_array()
        person = tax_unit.members
        required = person(
            "medicaid_person_is_required_to_file", period
        ) | at_filing_threshold(person, period, parameters)
        # The year's modified AGI includes Alaska's one-time energy relief,
        # which medicaid_magi_person leaves out.
        magi = person("medicaid_magi_person", period) + one_time_energy_relief(
            person, period, parameters
        )
        return claims * medicaid_external_claimed_sum(
            person, period, tax_unit("tax_unit_id", period), required * magi
        )


def at_filing_threshold(person, period, parameters):
    """Whether gross income is exactly the deduction of an unmarried dependent.

    IRC 6012(a)(1)(A) and (D)(ii) ask for a return at that amount itself, except
    from 2018 to 2025 (IRC 6012(f)). medicaid_person_is_required_to_file asks for
    more than that amount from somebody who heads a tax unit.
    """
    irs = parameters(period).gov.irs
    if irs.income.filing_requirement.standard_deduction_rule.applies:
        return False
    p = irs.deductions.standard
    earned = person("standard_deduction_worksheet_earned_income_person", period)
    earned_limit = p.dependent.additional_earned_income + max_(earned, 0)
    limited_basic = min_(p.amount.SINGLE, max_(p.dependent.amount, earned_limit))
    aged = person("age", period) >= p.aged_or_blind.age_threshold
    additions = aged.astype(int) + person("is_blind", period)
    threshold = limited_basic + additions * p.aged_or_blind.amount.SINGLE
    gross_income = person("medicaid_irs_gross_income", period)
    return np.round(gross_income - threshold, 2) == 0
