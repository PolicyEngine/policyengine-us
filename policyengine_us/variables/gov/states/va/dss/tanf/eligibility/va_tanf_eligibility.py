from policyengine_us.model_api import *


class va_tanf_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "VA TANF eligibility"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section30/",
        "https://www.dss.virginia.gov/relief/tanf/",
    )

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        income_eligible = spm_unit("va_tanf_income_eligibility", period)
        # At least one person must be a citizen or qualified noncitizen
        has_eligible_member = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        # no resource test for VA TANF
        return demographic_eligible & income_eligible & has_eligible_member

    def formula_2004_09_01(spm_unit, period, parameters):
        person = spm_unit.members
        dependent_child = person("va_tanf_is_dependent_child", period)
        immigration_eligible = person("va_tanf_child_immigration_eligible", period)
        has_eligible_child = spm_unit.any(dependent_child & immigration_eligible)
        income_eligible = spm_unit("va_tanf_income_eligibility", period)
        return has_eligible_child & income_eligible
