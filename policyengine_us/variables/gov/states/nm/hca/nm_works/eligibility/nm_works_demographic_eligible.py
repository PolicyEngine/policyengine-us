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

    def formula_2024_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        age = person("age", period.this_year)
        is_student = person("is_in_secondary_school", period.this_year)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        child_eligible = age < where(
            is_student, age_limit.student, age_limit.non_student
        )

        p = parameters(period).gov.states.nm.hca.nm_works.eligibility
        is_pregnant = person("is_pregnant", period.this_year)
        pregnancy_month = person("current_pregnancy_month", period)
        # A missing month defaults to 0, so pregnancy alone cannot qualify.
        pregnancy_eligible = is_pregnant & (
            pregnancy_month >= p.minimum_pregnancy_month
        )
        return spm_unit.any(child_eligible | pregnancy_eligible)
