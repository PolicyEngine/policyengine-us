from policyengine_us.model_api import *


class wv_works_assistance_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "West Virginia WORKS assistance group size"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=339"
    defined_for = StateCode.WV
    documentation = (
        "Defaults to SPM unit size excluding adult SSI recipients. Supply the "
        "actual assistance group size when other membership rules change it."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        adult = person("age_in_month", period) >= adult_age
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        size = spm_unit("spm_unit_size", period.this_year)
        return max_(size - spm_unit.sum(adult & receives_ssi), 0)
