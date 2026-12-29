from policyengine_us.model_api import *


class ga_tanf_deprivation_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the Georgia TANF deprivation requirement"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1315/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1319/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        dependent_child = person("ga_tanf_is_child", period) & person(
            "ga_tanf_child_age_eligible", period
        )
        deprived = person("ga_tanf_is_deprived_child", period)
        # Section 1319 denies a family whose dependent children all fail.
        # When one passes, Section 1205 leaves out only the others; see
        # ga_tanf_is_deprivation_excluded. Sections 1205 and 1630 treat a
        # pregnancy-only case separately, so it has no child to test.
        # Pregnancy does not exempt a child already born.
        return ~spm_unit.any(dependent_child) | spm_unit.any(deprived)
