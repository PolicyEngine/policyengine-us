from policyengine_core.periods import instant
from policyengine_us.model_api import *


class vt_ccfap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP countable income"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=10",
        # PDF pages 3-4, 9-10
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
    )

    def formula_2009_02_01(spm_unit, period, parameters):
        # Model February using the regulation in effect from February 9.
        date = max(period.start, instant("2009-02-09"))
        p = parameters(date).gov.states.vt.dcf.ccfap.income
        person = spm_unit.members
        year = period.this_year

        is_caretaker = person("vt_ccfap_is_primary_caretaker", period)
        is_minor = person("age", year) < p.minor_earnings_exclusion_age

        outside = person("vt_ccfap_outside_family", period)
        gross_income = add(spm_unit, period, p.sources)
        if np.any(outside):
            family_income = spm_unit.sum(
                where(outside, 0, add(person, period, p.sources))
            )
            gross_income = where(spm_unit.any(outside), family_income, gross_income)
        earned_sources = [source for source in p.sources if source in p.earned_sources]
        earnings = add(person, period, earned_sources)
        excluded_earnings = spm_unit.sum(
            where(is_minor & ~is_caretaker & ~outside, earnings, 0)
        )

        support_paid = person("vt_ccfap_child_support_paid", period)
        deductible_support = spm_unit.sum(
            where(is_caretaker & ~outside, max_(support_paid, 0), 0)
        )
        return max_(gross_income - excluded_earnings - deductible_support, 0)
