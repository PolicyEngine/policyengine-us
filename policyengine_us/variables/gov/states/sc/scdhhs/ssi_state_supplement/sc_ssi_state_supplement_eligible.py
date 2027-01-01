from policyengine_us.model_api import *
from policyengine_us.tools.general import round_to_cents
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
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
        "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_402.docx",
        "https://www.ecfr.gov/current/title-20/section-416.1205",
        "https://www.ecfr.gov/current/title-20/section-416.202",
        "https://www.scdhhs.gov/communications/social-security-and-supplemental-security-income-cost-living-adjustment-increases-0",
    )
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        # Per S.C. Code Regs. 126-920: aged/blind/disabled + CRCF + income < NIL
        is_aged_blind_disabled = person(
            "is_ssi_aged_blind_disabled", period.this_year
        ) & ssi_age_reached(person, period, parameters)
        in_facility = person("is_in_residential_care_facility", period)
        p = parameters(period).gov.states.sc.scdhhs.ssi_state_supplement
        nil = p.net_income_limit
        countable_income = person("sc_ssi_state_supplement_countable_income", period)
        ssi = person("ssi", period)
        receives_ssi = (ssi > 0) | person("receives_ssi", period)
        status = person("immigration_status", period.this_year)
        citizen = status == status.possible_values.CITIZEN
        immigration_eligible = citizen | person(
            "is_ssi_qualified_noncitizen", period.this_year
        )
        # Manual 403.06 exempts SSI recipients from resource checks. Count
        # only the resident's resources: 402.07 excludes a spouse living
        # elsewhere and 126-920(B) treats two resident spouses individually.
        resources = round_to_cents(person("ssi_countable_resources", period.this_year))
        resource_limit = parameters(
            period
        ).gov.ssa.ssi.eligibility.resources.limit.individual
        resource_eligible = resources <= resource_limit
        income_eligible = (countable_income + ssi) < nil
        # 126-920(A)(6): the home has a participation agreement with the state.
        has_agreement = person("sc_ssi_state_supplement_facility_has_agreement", period)
        return (
            is_aged_blind_disabled
            & in_facility
            & has_agreement
            & income_eligible
            & (receives_ssi | (immigration_eligible & resource_eligible))
        )
