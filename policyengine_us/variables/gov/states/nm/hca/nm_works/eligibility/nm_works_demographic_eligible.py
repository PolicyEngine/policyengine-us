from policyengine_us.model_api import *


class nm_works_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works demographic eligibility"
    definition_period = MONTH
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0400.html",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=14",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=16",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_2024_07_01(spm_unit, period):
        person = spm_unit.members
        # State plan 9.3 and 9.4: the group includes a dependent child, and a
        # person without a qualifying status can't be included in it.
        child = person("nm_works_dependent_child_eligible", period) & person(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        return spm_unit.any(child | person("nm_works_qualifying_pregnancy", period))
