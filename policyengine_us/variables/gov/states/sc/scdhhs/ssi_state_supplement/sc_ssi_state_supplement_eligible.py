from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_abd_status,
    ssi_age_reached,
)


class sc_ssi_state_supplement_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "South Carolina SSI State Supplement eligible"
    reference = (
        "https://www.law.cornell.edu/regulations/south-carolina/R-126-920",
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        # Per S.C. Code Regs. 126-920: aged/blind/disabled + CRCF + income < NIL
        is_aged_blind_disabled = ssi_abd_status(
            person, period.this_year
        ) & ssi_age_reached(person, period, parameters)
        in_facility = person("is_in_residential_care_facility", period)
        p = parameters(period).gov.states.sc.scdhhs.ssi_state_supplement
        nil = p.net_income_limit
        countable_income = person("sc_ssi_state_supplement_countable_income", period)
        ssi = person("ssi", period)
        income_eligible = (countable_income + ssi) < nil
        # 126-920(A)(6): the home has a participation agreement with the state.
        has_agreement = person("sc_ssi_state_supplement_facility_has_agreement", period)
        return is_aged_blind_disabled & in_facility & has_agreement & income_eligible
