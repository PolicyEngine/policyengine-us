from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    full_time_student,
    has_entry,
    in_k12_school,
    is_enrolled,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf.eligibility.hi_tanf_work_eligible_person import (
    computed_work_eligibility,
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
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/678-.pdf#page=6",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=4",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=82",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        year = period.this_year
        person = spm_unit.members
        member = person("hi_tanf_unit_member", period)
        minor_parent = person("hi_tanf_independent_minor_parent", period)
        # State plan p. 82 protects high school or equivalent enrollment.
        in_school = in_k12_school(person, period) | person(
            "is_in_secondary_school", year
        )
        part_time = person("hi_tanf_part_time_secondary_student", year)
        if period.start >= (2023, 10, 1):
            enrolled = in_school | part_time
        else:
            enrolled = in_school & full_time_student(person, period) & ~part_time
            if period.start >= (2009, 9, 1):
                # HAR 17-656.1-2 counts every enrolled pupil as full-time.
                # Use the parent's own K-12 entry here. A false full-time
                # flag alone can also mean the parent has left school.
                own = has_entry(person, "is_in_k12_school", period)
                enrolled = (
                    enrolled
                    | part_time
                    | person("is_in_secondary_school", year)
                    | (own & person("is_in_k12_school", year))
                )
        student_parent = minor_parent & enrolled
        work = person("hi_tanf_work_eligible_person", period)
        entered = has_entry(person, "hi_tanf_work_eligible_person", period)
        if np.any(entered) and not np.all(entered):
            work = where(entered, work, computed_work_eligibility(person, period))
        working = member & work
        if period.start < (2009, 9, 1):
            work_eligible = spm_unit.any(working & ~student_parent)
        else:
            # Each adult in the grant must be a minor parent in school.
            # Adults include people 18 or older who are no longer dependent
            # children, even if exempt from work. A minor is an adult only as
            # the head of household, and only an adult can be work-eligible
            # (HAR 17-656.1-2). Without an entered head, each minor parent
            # counts.
            minor = person("age_in_month", period) < 18
            grown = ~minor & ~person("hi_tanf_child_eligible", period)
            head = member & (minor | grown) & person("is_household_head", year)
            adult = member & where(
                minor & spm_unit.project(spm_unit.any(head)),
                head,
                work | minor_parent | grown,
            )
            # A minor head who isn't known as a parent has no work status, so
            # the other minors keep theirs.
            known_head = spm_unit.any(head & (minor_parent | grown))
            working = working & (adult | ~spm_unit.project(known_head))
            work_eligible = spm_unit.any(working) & spm_unit.any(
                adult & ~student_parent & ~(minor & head & enrolled)
            )
        months = spm_unit("hi_tanf_full_months_received", period)
        # The month after an entered zero follows at most one full month.
        name, last_month = "hi_tanf_full_months_received", period.last_month
        first_month = (spm_unit(name, last_month) == 0) & has_entry(
            spm_unit, name, last_month, "spm_units"
        )
        months = where((months < 0) & first_month, 1, months)
        # Pregnancy alone qualifies only from month nine (HAR 17-656.1-15(e)).
        new_pregnancy = spm_unit("hi_tanf_pregnancy_only", period) & ~is_enrolled(
            spm_unit, period
        )
        used_full_months = where(
            months < 0, ~new_pregnancy, months >= p.full_months_before_reduction
        )
        need = spm_unit("hi_tanf_standard_of_need", period)
        return where(
            used_full_months & work_eligible,
            spm_unit("hi_tanf_maximum_benefit", period),
            full_standard_of_assistance(need, p),
        )
