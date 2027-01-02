from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def part_time_pupil_at_18(person, period, parameters):
    # State plan D: only a reported no overrides presumed full-time attendance.
    year = period.this_year
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    # The full-time requirement starts in the month of the 18th birthday.
    age = each_age_in_month(person, period)
    return (
        (age >= limits.non_student)
        & (age < limits.student)
        & (person("is_in_secondary_school", year) | person("is_in_k12_school", year))
        & reported(person, "is_full_time_student", year)
        & ~person("is_full_time_student", year)
    )


class nv_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF demographic eligibility"
    documentation = (
        "Under A-322, pregnancy alone qualifies the unit only in months "
        "for which current_pregnancy_month is reported as six or more. "
        "Without any entry, pregnancy alone does not qualify. Enter every "
        "month, with zero after the birth: a month left blank can take over "
        "the entry of the month before."
    )
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=5",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=12",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=13",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_2020_12_31(spm_unit, period, parameters):
        p = parameters(period).gov
        person = spm_unit.members
        year = period.this_year
        # A-323 accepts either school entry for a full-time pupil.
        part_time = part_time_pupil_at_18(person, period, parameters)
        secondary = person("is_in_secondary_school", year)
        student = (secondary | person("is_in_k12_school", year)) & ~part_time
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        child = person("age", year) < where(
            student, age_limit.student, age_limit.non_student
        )

        pregnant = person("is_pregnant", year)
        month = person("current_pregnancy_month", period)
        first_month = p.states.nv.dwss.tanf.eligibility.pregnancy_month
        too_early = pregnant & (month < first_month)
        qualifies = child | (pregnant & ~too_early)
        excluded_only = spm_unit.any(too_early | part_time) & ~spm_unit.any(qualifies)
        return spm_unit("is_demographic_tanf_eligible", period) & ~excluded_only
