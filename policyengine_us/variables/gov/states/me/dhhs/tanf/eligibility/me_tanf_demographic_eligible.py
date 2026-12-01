from policyengine_us.model_api import *


class me_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Demographically eligible for Maine TANF"
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_1997_06_12(spm_unit, period, parameters):
        age = spm_unit.members("age", period.this_year)
        is_student = spm_unit.members("is_in_secondary_school", period)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        is_eligible_child = age < where(
            is_student, age_limit.student, age_limit.non_student
        )

        is_pregnant = spm_unit.members("is_pregnant", period.this_year)
        pregnancy_month = spm_unit.members("current_pregnancy_month", period)
        minimum_month = parameters(period).gov.states.me.dhhs.tanf.pregnancy_month
        # The seventh through ninth months approximate the final 90 days.
        is_eligible_pregnancy = is_pregnant & (pregnancy_month >= minimum_month)
        return spm_unit.any(is_eligible_child | is_eligible_pregnancy)
