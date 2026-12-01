from policyengine_us.model_api import *


class al_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Alabama TANF eligibility"
    definition_period = MONTH
    reference = (
        # Ala. Admin. Code rr. 660-2-2-.15, .17, .20, and .36, PDF pages 13–15, 18, 27–28.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2023/10/DHR-FAD-595-Oct.23.pdf#page=1",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=2",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age", year)
        is_student = person("is_in_secondary_school", year)
        age_limit = where(is_student, p.student, p.non_student)
        is_child = age < age_limit
        has_eligible_status = person("is_citizen_or_legal_immigrant", year)
        has_eligible_child = spm_unit.any(is_child & has_eligible_status)
        return has_eligible_child & spm_unit("al_tanf_income_eligible", period)
