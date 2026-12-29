from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    in_k12_school,
    is_enrolled,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    full_standard_of_assistance,
)


class hi_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF standard of assistance for the payment month"
    unit = USD
    definition_period = MONTH
    # HAR 17-678-3.01 and 17-678-5, PDF pages 7-8
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7"
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        year = period.this_year
        person = spm_unit.members
        member = person("hi_tanf_unit_member", period)
        minor_parent = person("hi_tanf_independent_minor_parent", period)
        adult = (
            (person("age_in_month", period) >= 18)
            & ~person("hi_tanf_child_eligible", period)
        ) | minor_parent
        # An independent minor parent in full-time school keeps the full
        # standard. College alone doesn't count.
        in_school = in_k12_school(person, period) | person(
            "is_in_secondary_school", year
        )
        student_parent = (
            minor_parent
            & in_school
            & full_time_student(person, period)
            & ~person("hi_tanf_part_time_secondary_student", year)
        )
        work_eligible = spm_unit.any(
            member & person("hi_tanf_work_eligible_person", period)
        )
        other_adult = spm_unit.any(member & adult & ~student_parent)
        months = spm_unit("hi_tanf_full_months_received", period)
        # Pregnancy alone qualifies only from month nine (HAR 17-656.1-15(e)).
        new_pregnancy = spm_unit("hi_tanf_pregnancy_only", period) & ~is_enrolled(
            spm_unit, period
        )
        used_full_months = where(
            months < 0, ~new_pregnancy, months >= p.full_months_before_reduction
        )
        need = spm_unit("hi_tanf_standard_of_need", period)
        return where(
            used_full_months & work_eligible & other_adult,
            spm_unit("hi_tanf_maximum_benefit", period),
            full_standard_of_assistance(need, p),
        )
