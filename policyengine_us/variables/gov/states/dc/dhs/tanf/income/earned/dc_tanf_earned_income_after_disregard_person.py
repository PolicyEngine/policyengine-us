from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    FIRST_STUDENT_LIMIT_YEAR,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class dc_tanf_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "DC Temporary Assistance for Needy Families (TANF) earned income after disregard per person"
    unit = USD
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11"
    defined_for = StateCode.DC
    documentation = (
        "Children aged 5 to 17 are assumed to attend school full time. "
        "For a 16- or 17-year-old who left school, enter is_in_k12_school "
        "as false or dc_pap_full_time_secondary_student as 0 for the month. "
        "Without that entry, a two-person POWER applicant household with "
        "only the teenager's $9,360 in wages gets $7,548 instead of $108 in 2026."
    )

    def formula(person, period, parameters):
        gross_earnings = person("dc_tanf_gross_earned_income", period)
        p = parameters(period).gov.states.dc.dhs.tanf.income.deductions
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        earnings_after_flat_exclusion = max_(
            gross_earnings - p.work_related_expense.amount, 0
        )
        percentage_disregard = (
            earnings_after_flat_exclusion * p.earned_income_disregard.percentage
        )
        counted = where(
            enrolled,
            # For enrolled recipients, DC applies a flat and a percentage deduction.
            max_(earnings_after_flat_exclusion - percentage_disregard, 0),
            # For new applicants, DC applies only a flat deduction.
            earnings_after_flat_exclusion,
        )
        if period.start.year < FIRST_STUDENT_LIMIT_YEAR:
            return counted

        child = person("dc_pap_eligible_child", period)
        if not child.any():
            return counted
        tanf = parameters(period).gov.states.dc.dhs.tanf
        # At 18, child eligibility already requires full-time secondary school.
        age = person("age_in_month", period)
        older_student = age >= tanf.age_threshold.minor_child
        student = older_student | qualifying_pupil(person, period, tanf)
        return where(child & student, 0, counted)


def qualifying_pupil(person, period, tanf):
    year = period.this_year
    secondary = person("is_in_secondary_school", year)
    # Another person's entry fills missing rows with false. Restore the
    # is_in_k12_school age assumption only for rows without an answer.
    entered = reported(person, "is_full_time_student", year)
    attends_full_time = person("is_full_time_student", year)
    in_school = secondary | where(
        reported(person, "is_in_k12_school", year),
        person("is_in_k12_school", year),
        (person("age", year) >= 5) | (entered & attends_full_time),
    )
    not_full_time = entered & ~attends_full_time
    status = person("dc_pap_full_time_secondary_student", period)
    full_time = where(status == -1, in_school & ~not_full_time, status == 1)

    # Section 4-205.11(a)(4) also covers part-time pupils without full-time
    # jobs. Use the GAC hours threshold and require evidence of part-time work.
    hours = person("weekly_hours_worked", year)
    higher = tanf.work_requirement.required_hours.single_parent.higher
    part_time_job = (hours > 0) & (hours < getattr(higher, "amount", 0))
    return full_time | (secondary & not_full_time & part_time_job)
