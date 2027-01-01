from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.ade.oec.sra.income.ar_sra_countable_income import (
    sra_adult,
)


class is_ar_sra_li_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Activity-eligible for Arkansas SRA Low-Income track"
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = "https://dese.ade.arkansas.gov/Files/FSU-Procedural-Manual-June-2023_UPDATED_20230629075344.pdf#page=16"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.ade.oec.sra.eligibility
        person = spm_unit.members
        is_adult = sra_adult(person, period, parameters)
        hours = person("weekly_hours_worked", period.this_year)
        # FSU §4.1.5.4 converts full-time college (12+ credits @ 2.5 hr/credit ≥ 30 hr)
        # into work-equivalent; K-12 students excluded (rule applies to post-secondary).
        is_student = person("is_full_time_college_student", period.this_year)
        meets_activity = (hours >= p.activity_hours_li) | is_student
        has_adult = spm_unit.sum(is_adult) > 0
        all_adults_qualify = spm_unit.sum(is_adult & ~meets_activity) == 0
        ccdf_fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        return (has_adult & all_adults_qualify) | ccdf_fallback
