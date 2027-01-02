from policyengine_us.model_api import *


def _replace_annual_child_support(spm_unit, period, unearned):
    person = spm_unit.members
    member = person("va_tanf_unit_member", period)
    annual_support_share = add(person, period, ["child_support_received"])
    monthly_support = max_(spm_unit("va_tanf_child_support_received", period), 0)
    # The excluded caregiver may collect support for an included child.
    personal = spm_unit.sum(where(member, unearned - annual_support_share, 0))
    return personal + monthly_support


class va_tanf_unearned_income_before_deductions(Variable):
    value_type = float
    entity = SPMUnit
    label = "Virginia TANF unearned income before disregards"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=31"

    def formula(spm_unit, period, parameters):
        # Use the earliest shared income categories for historical Virginia income.
        sources = parameters.gov.hhs.tanf.cash.income.sources.unearned("2010-07-01")
        unearned = add(spm_unit.members, period, sources)
        return _replace_annual_child_support(spm_unit, period, unearned)

    def formula_2010_07(spm_unit, period, parameters):
        unearned = spm_unit.members("tanf_gross_unearned_income", period)
        return _replace_annual_child_support(spm_unit, period, unearned)

    def formula_2010_11(spm_unit, period, parameters):
        unearned = spm_unit.members("tanf_gross_unearned_income", period)
        # §305.4 A.37 (July 2024). Compare each member's annual cents
        # before dividing by twelve so $119.99 stays below the limit.
        if period.start >= (2024, 7, 1):
            p = parameters(period).gov.states.va.dss.tanf.income
            interest = spm_unit.members("interest_income", period.this_year).astype(
                np.float64
            )
            cents = np.rint(interest * 100)
            limit = p.small_interest_limit * MONTHS_IN_YEAR * 100
            small = (cents > 0) & (cents < limit)
            unearned = unearned - where(small, interest / MONTHS_IN_YEAR, 0)
        deemed = spm_unit("va_tanf_income_deemed_from_ineligible_adults", period)
        return _replace_annual_child_support(spm_unit, period, unearned) + deemed
