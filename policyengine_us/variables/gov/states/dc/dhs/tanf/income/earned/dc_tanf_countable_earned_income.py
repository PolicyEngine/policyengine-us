from policyengine_us.model_api import *


class dc_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Temporary Assistance for Needy Families (TANF) countable earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        earned_income = person("dc_tanf_earned_income_after_disregard_person", period)
        member = person("dc_tanf_is_assistance_unit_member", period)
        excluded = person("dc_tanf_excluded_student_age_dependent", period)
        member = member & ~excluded
        return spm_unit.sum(earned_income * member)
