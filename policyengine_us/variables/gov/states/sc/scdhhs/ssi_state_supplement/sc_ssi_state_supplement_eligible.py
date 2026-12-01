from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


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

        applies = in_facility & person("sc_ssi_state_supplement_applies", period)
        spouse_index = _ssi_spouse_index(person, year)
        spouse = np.maximum(spouse_index, 0)
        # Regulation 126-920(B) treats two resident applicants individually.
        deem_spouse = (
            (spouse_index >= 0)
            & ~applies[spouse]
            & ~person("sc_ssi_state_supplement_spousal_deeming_exempt", period)
        )
        own_resources = person("sc_ssi_state_supplement_countable_resources", period)
        military_exclusion = person(
            "ssi_resource_deeming_excluded_military_resources", period
        )
        spouse_resources = max_(own_resources[spouse] - military_exclusion[spouse], 0)
        resources = own_resources + where(deem_spouse, spouse_resources, 0)
        limits = p.gov.ssa.ssi.eligibility.resources.limit
        limit = where(deem_spouse, limits.couple, limits.individual)
        resource_eligible = np.round(resources.astype(np.float64), 2) <= limit

        return (
            is_aged_blind_disabled
            & applies
            & income_eligible
            & resource_eligible
            & person("sc_ssi_state_supplement_immigration_eligible", period)
        )
