from policyengine_us.model_api import *


class nv_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF demographic eligibility"
    definition_period = MONTH
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=5"
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_2020_12_31(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov
        age = person("age", period.this_year)
        student = person("is_in_secondary_school", period.this_year)
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        child_eligible = age < where(student, age_limit.student, age_limit.non_student)

        pregnant = person("is_pregnant", period.this_year)
        pregnancy_month = person("current_pregnancy_month", period)
        minimum_month = p.states.nv.dwss.tanf.eligibility.pregnancy_month
        pregnancy_eligible = pregnant & (pregnancy_month >= minimum_month)
        return spm_unit.any(child_eligible | pregnancy_eligible)
