from policyengine_us.model_api import *


class nm_works_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works demographic eligibility"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_2024_07_01(spm_unit, period):
        person = spm_unit.members
        return spm_unit.any(
            person("nm_works_dependent_child_eligible", period)
            | person("nm_works_qualifying_pregnancy", period)
        )
