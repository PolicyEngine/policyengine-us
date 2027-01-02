from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_external_claimed_sum,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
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
        gross = person("medicaid_irs_gross_income", period)
        # The year's modified AGI includes Alaska's one-time energy relief,
        # which medicaid_magi_person leaves out.
        magi = person("medicaid_magi_person", period) + one_time_energy_relief(
            person, period, parameters
        )
        # Only a one-person return identifies whose AGI this is. Without
        # individual amounts it is also a lower bound on gross income.
        supplied = reported(tax_unit, "adjusted_gross_income", period)
        use_agi = False
        if supplied.any():
            alone = tax_unit.project(supplied & (tax_unit.nb_persons() == 1))
            use_agi = (
                alone
                & (gross == 0)
                & (magi == 0)
                & ~reported(person, "medicaid_irs_gross_income", period)
                & ~reported(person, "medicaid_magi_person", period)
                & ~reported(person, "medicaid_adjusted_gross_income_person", period)
            )
            agi = person.tax_unit("adjusted_gross_income", period)
            magi = where(use_agi, agi, magi)
            gross = where(use_agi, agi, gross)
        required = must_file(person, period, parameters, gross, use_agi)
        return claims * medicaid_external_claimed_sum(
            person, period, tax_unit("tax_unit_id", period), required * magi
        )


def must_file(person, period, parameters, gross, use_agi):
    """Whether an unmarried dependent with a tax unit of their own must file.

    The person's own entry of medicaid_person_is_required_to_file decides.
    Somebody else's entry makes that variable false for everybody without one,
    so the gross income test stands here too. IRC 6012(a)(1)(A) and (D)(ii) ask
    for a return at the threshold itself, which only age raises. From 2018 to
    2025 (IRC 6012(f)) it takes more than the standard deduction, which
    blindness raises as well.
    """
    name = "medicaid_person_is_required_to_file"
    irs = parameters(period).gov.irs
    more_than_deduction = irs.income.filing_requirement.standard_deduction_rule.applies
    p = irs.deductions.standard
    earned = person("standard_deduction_worksheet_earned_income_person", period)
    earned_limit = p.dependent.additional_earned_income + max_(earned, 0)
    limited_basic = min_(p.amount.SINGLE, max_(p.dependent.amount, earned_limit))
    # AGI alone doesn't say how much was earned. Require filing only
    # when even the maximum dependent deduction cannot shelter it.
    limited_basic = where(use_agi, p.amount.SINGLE, limited_basic)
    aged = person("age", period) >= p.aged_or_blind.age_threshold
    additions = aged.astype(int) + more_than_deduction * person("is_blind", period)
    threshold = limited_basic + additions * p.aged_or_blind.amount.SINGLE
    excess = np.round(gross - threshold, 2)
    reached = excess > 0 if more_than_deduction else excess >= 0
    required = person(name, period)
    return where(reported(person, name, period), required, required | reached)
