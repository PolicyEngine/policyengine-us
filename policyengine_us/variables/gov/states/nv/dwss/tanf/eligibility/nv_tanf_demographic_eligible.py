from policyengine_us.model_api import *


class nv_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF demographic eligibility"
    documentation = (
        "Pregnancy alone qualifies from the sixth month. If no positive "
        "current_pregnancy_month is reported for the year, the model assumes "
        "that a pregnant person has reached this month."
    )
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=5",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=13",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_2020_12_31(spm_unit, period, parameters):
        p = parameters(period).gov
        person = spm_unit.members
        year = period.this_year
        student = person("is_in_secondary_school", year)
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        child = person("age", year) < where(
            student, age_limit.student, age_limit.non_student
        )

        pregnant = person("is_pregnant", year)
        month = person("current_pregnancy_month", period)
        # Sum the year so that a zero after birth differs from no report.
        month_reported = person("current_pregnancy_month", year, options=[ADD]) > 0
        first_month = p.states.nv.dwss.tanf.eligibility.pregnancy_month
        too_early = pregnant & month_reported & (month < first_month)
        qualifies = child | (pregnant & ~too_early)
        only_early_pregnancy = spm_unit.any(too_early) & ~spm_unit.any(qualifies)
        return spm_unit("is_demographic_tanf_eligible", period) & ~only_early_pregnancy
