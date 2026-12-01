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

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.vt.dcf.ccfap.income.sources
        return add(spm_unit, period, sources)

    def formula_2009_02_09(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.ccfap.income
        person = spm_unit.members
        year = period.this_year

        # Use parents and nondependents as primary caretakers.
        is_caretaker = person("is_parent", year) | ~person(
            "is_tax_unit_dependent", year
        )
        is_minor = person("age", year) < p.minor_earnings_exclusion_age

        gross_income = add(spm_unit, period, p.sources)
        earnings = sum(
            person(source, period) for source in p.sources if source in p.earned_sources
        )
        excluded_earnings = spm_unit.sum(where(is_minor & ~is_caretaker, earnings, 0))

        # The input represents regular child support paid to another household.
        support_paid = person("child_support_expense", period)
        deductible_support = spm_unit.sum(where(is_caretaker, support_paid, 0))
        return max_(gross_income - excluded_earnings - deductible_support, 0)
