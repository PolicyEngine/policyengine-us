from policyengine_us.model_api import *


class sc_ssi_state_supplement_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement eligible"
    reference = (
        # S.C. Code Regs. 126-920(A)(3), (5), and (B), PDF pages 28-29.
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=28",
        # SCDHHS MPPM 403.03 and 403.06.
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        year = period.this_year
        is_aged_blind_disabled = person("is_ssi_aged_blind_disabled", year)
        in_facility = person("is_in_residential_care_facility", period)
        p = parameters(period)
        nil = p.gov.states.sc.scdhhs.ssi_state_supplement.net_income_limit
        countable_income = person("ssi_countable_income_monthly", period)
        ssi = person("ssi", period)
        income_eligible = (countable_income + ssi) < nil

        countable_resources = person("ssi_countable_resources", year)
        individual_limit = p.gov.ssa.ssi.eligibility.resources.limit.individual
        resource_eligible = countable_resources <= individual_limit

        immigration_status = person("immigration_status", year)
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
        is_qualified_noncitizen = person("is_ssi_qualified_noncitizen", year)
        immigration_eligible = is_citizen | is_qualified_noncitizen

        return (
            is_aged_blind_disabled
            & in_facility
            & income_eligible
            & resource_eligible
            & immigration_eligible
        )
