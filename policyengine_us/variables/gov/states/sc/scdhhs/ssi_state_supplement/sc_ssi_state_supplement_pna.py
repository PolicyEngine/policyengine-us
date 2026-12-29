from policyengine_us.model_api import *
from policyengine_us.tools.sc_oss_inputs import oss_monthly_income
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    before_combined_limit,
)


class sc_ssi_state_supplement_pna(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement personal needs allowance"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=28",
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Section_100.docx",
        "https://www.scdhhs.gov/sites/dhhs/files/%282022-12-22%29%20Rate%20Information%20-%20OSS%20Payment%20Rates%20-%20Medicaid%20Bulletin%20%281%29.pdf",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = "sc_ssi_state_supplement_eligible"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        ssi_only = (
            before_combined_limit(
                person, period, "sc_ssi_state_supplement_countable_income"
            )
            == 0
        )
        return where(ssi_only, p.ssi_only, p.other_income)

    def formula_2023_01_01(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        # Manual section 103.10: the higher amount goes to a resident who
        # "receives any income from other sources", before SSI's disregards.
        countable = (
            before_combined_limit(
                person, period, "sc_ssi_state_supplement_countable_income"
            )
            != 0
        )

        earned, unearned = oss_monthly_income(person, period, parameters)
        has_other_income = (earned > 0) | (unearned > 0) | countable
        return where(has_other_income, p.other_income, p.ssi_only)
