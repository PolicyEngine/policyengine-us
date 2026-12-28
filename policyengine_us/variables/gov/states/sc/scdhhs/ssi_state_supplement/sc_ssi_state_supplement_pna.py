from policyengine_us.model_api import *


class sc_ssi_state_supplement_pna(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement personal needs allowance"
    unit = USD
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=28",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Section_100.docx",
        "https://www.scdhhs.gov/sites/dhhs/files/%282022-12-22%29%20Rate%20Information%20-%20OSS%20Payment%20Rates%20-%20Medicaid%20Bulletin%20%281%29.pdf",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = "sc_ssi_state_supplement_eligible"

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        ssi_only = person("sc_ssi_state_supplement_countable_income", period) == 0
        return where(ssi_only, p.ssi_only, p.other_income)

    def formula_2023_01_01(person, period, parameters):
        p = parameters(
            period
        ).gov.states.sc.scdhhs.ssi_state_supplement.personal_needs_allowance
        # Recurring non-SSI income qualifies before SSI disregards.
        income_period = period.this_year
        has_other_income = (
            (person("ssi_earned_income", income_period) > 0)
            | (person("ssi_unearned_income", income_period) > 0)
            | (person("sc_ssi_state_supplement_countable_income", period) != 0)
        )
        return where(has_other_income, p.other_income, p.ssi_only)
