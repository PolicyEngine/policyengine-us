from policyengine_us.model_api import *


class ok_tanf_has_adult(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF assistance unit includes an adult"
    definition_period = MONTH
    # PDF pages 5, 26
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=5"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        year = period.this_year
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        is_adult = person("age", year) >= where(
            full_time_secondary, age_limit.student, age_limit.non_student
        )
        return spm_unit.any(member & is_adult)
