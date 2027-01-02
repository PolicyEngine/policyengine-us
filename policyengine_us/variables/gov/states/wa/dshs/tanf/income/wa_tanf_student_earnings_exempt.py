from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.usda.snap.eligibility.student.meets_snap_non_parent_student_exception import (
    entered_by_person,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)

# A child at least this many years younger could be somebody's own child.
YEARS_BETWEEN_PARENT_AND_CHILD = 15


def _may_have_own_child_in_unit(person, period):
    """Whether a child in the unit could be this person's own, by what is entered.

    Parent ids rule it out: when both share a parent, or when both parents of the
    child are named. Somebody who is named as a parent is a caretaker already.
    """
    year = period.this_year
    age = person("age", year)
    is_child = (age < 18) | person("is_in_secondary_school", year)
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    own_index = np.arange(person.count)
    found = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        same_parent = np.zeros(person.count, dtype=bool)
        both_named = np.ones(person.count, dtype=bool)
        for ids in (first, second):
            named = ids[member]
            same_parent |= (named != 0) & ((named == first) | (named == second))
            both_named &= named != 0
        found |= (
            (member >= 0)
            & (member != own_index)
            & is_child[member]
            & (age - age[member] >= YEARS_BETWEEN_PARENT_AND_CHILD)
            & ~same_parent
            & ~both_named
        )
    return found


def _is_unit_caretaker(person, period):
    """Identify adult/head caretakers whose earnings are not child-exempt."""
    year = period.this_year
    spm_unit = person.spm_unit
    is_hh_head = person("is_household_head", year)
    is_spouse = (person.marital_unit.nb_persons() >= 2) | person(
        "is_tax_unit_spouse", year
    )
    age = person("age", year)
    # WAC 388-408-0015 & DSHS EA-Z Manual (Age Requirements): an 18+ parent is
    # an adult caretaker (including an unmarried co-parent), whereas an
    # unmarried minor parent (< 18) living with an older parent/caretaker
    # remains a dependent child.
    is_adult_parent = (age >= 18) & person("is_parent", year)
    # When is_household_head is not explicitly supplied, identify the unit's
    # caretaker(s) as the oldest member(s) when no older adult (>= 19) is
    # present and the member either cares for a younger member or is 18+.
    needs_head = ~spm_unit.any(is_hh_head)
    oldest = age == spm_unit.max(age)
    has_younger_member = age > spm_unit.min(age)
    implied_head = needs_head & oldest & (has_younger_member | (age >= 18))
    return is_hh_head | is_spouse | is_adult_parent | implied_head


def _is_minor_for_pupil_wages(person, period, parameters):
    """Use the age on the first day when the 18th birthday is known."""
    year = period.this_year
    minor = person("is_child", year)
    if period.start < instant("2010-07-01"):
        return minor
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    # DSHS Income - Special Types uses age on the first day of the month.
    birthday_on_first = (
        person("social_security_birth_month", year) == period.start.month
    ) & (person("social_security_birth_day", year) == 1)
    return minor | (
        (person("age", year) == p.non_student)
        & (
            (person("age_in_month", period) < p.non_student)
            | (
                ~birthday_on_first
                & (person("age_in_month", period.last_month) < p.non_student)
            )
        )
    )


def get_wa_pupil_wages_left_out(person, period, parameters):
    """Whether somebody's wages stay out because of school, up to the age of 18.

    Under 18 any entry for school is enough. At 18 it takes full-time secondary
    school, which is assumed unless is_full_time_student is false or
    wa_tanf_attends_school_part_time is true. The wages of a head, a spouse and a
    parent of 18 or older count.
    """
    p = parameters(period).gov.states.wa.dshs.tanf.income
    year = period.this_year
    age = person("age", year)
    is_minor = _is_minor_for_pupil_wages(person, period, parameters)
    full_time_student = person("is_full_time_student", year)
    # An entry for somebody else stores false for this student.
    not_entered = has_input_for_period(
        person.simulation, "is_full_time_student", year
    ) and ~entered_by_person(person, "is_full_time_student", year)
    # Read is_in_k12_school unconditionally for dependency tracking, but
    # only treat it as an independent enrollment signal when explicitly
    # supplied or reformed (so its age 5-17 default does not override an
    # explicit is_full_time_student=False non-enrollment input).
    k12_school = person("is_in_k12_school", year)
    explicit_k12 = where(
        has_input_for_period(person.simulation, "is_in_k12_school", year)
        | reform_changed_variable(
            person.simulation.tax_benefit_system, "is_in_k12_school", year
        ),
        k12_school,
        False,
    )
    # DSHS EA-Z Manual (Income - Special Types, item 3; Jan 2018 rev #990):
    # exclude earnings of any enrolled dependent child through age 17
    # regardless of full/part-time status or weekly hours worked.
    enrolled_minor = is_minor & (
        full_time_student
        | explicit_k12
        | person("is_in_k12_nonpublic_school", year)
        | person("is_in_secondary_school", year)
        | person("is_part_time_college_student", year)
        | person("technical_institution_student", year)
    )
    # WAC 388-450-0070(2)(a) & WAC 388-404-0005(1)(b): full-time secondary
    # dependent students under age 19 also qualify for TANF child disregard.
    secondary_student_under_max_age = (
        (age < p.student_secondary_max_age)
        & person("is_in_secondary_school", year)
        & (full_time_student | not_entered)
        & ~person("wa_tanf_attends_school_part_time", year)
    )
    return (enrolled_minor | secondary_student_under_max_age) & ~_is_unit_caretaker(
        person, period
    )


def _another_error_is_left(person, period, parameters):
    """Whether the student's wages make up for an error that is still there.

    One is a dependent on SSI who could be a parent, the second somebody without a
    status for TANF or SFA who counts in the unit, and the third a business loss.
    """
    # These two files import this one.
    from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
        get_wa_parent_on_ssi_is_open,
    )
    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        get_wa_loss_keeps_grant,
        get_wa_student_makes_up_for_status,
    )

    spm_unit = person.spm_unit
    return (
        get_wa_parent_on_ssi_is_open(spm_unit, period, parameters)
        | get_wa_student_makes_up_for_status(spm_unit, period, parameters)
        | get_wa_loss_keeps_grant(spm_unit, period, parameters)
    )


def _support_next_to_ssi_is_open(person, period, parameters):
    """Whether somebody gets SSI and it is open how much of the support counts.

    Support for a child counts in full before approval and goes to the state
    afterwards (WAC 388-450-0162(2)(a) and 388-422-0005). An adult's entry doesn't
    say whom the support is for, and a child's entry says when it counts only with
    wa_tanf_is_new_applicant. Until then the deduction for somebody on SSI comes
    off the support, which can make the grant too high.
    """
    # These two files import this one.
    from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
        get_wa_on_ssi,
    )
    from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
        _is_child_in_unit,
    )

    spm_unit = person.spm_unit
    settled = spm_unit("wa_tanf_is_new_applicant", period) & _is_child_in_unit(
        person, period, parameters
    )
    gets_support = person("child_support_received", period.this_year) > 0
    return spm_unit.any(get_wa_on_ssi(person, period)) & spm_unit.any(
        gets_support & ~settled
    )


class wa_tanf_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Washington TANF student earnings exemption"
    documentation = (
        "A pupil's wages stay out through the month of the 18th birthday. "
        "Enter monthly_age for that month and the month before to show it. "
        "If social_security_birth_month and social_security_birth_day show a "
        "birthday on the first, they count from that month. At 18 they still "
        "stay out while the pupil is in secondary school full time. "
        "The wages of a student of 19 or 20 stay out next to a younger sibling. "
        "They count when a child in the family could be the student's own: one who "
        "is at least 15 years younger. To show that the two are siblings, enter "
        "the same parent id for both, or both parent ids of the child. They also "
        "count next to somebody on SSI if the family gets child support, unless the "
        "support is entered for a child and wa_tanf_is_new_applicant is true. And "
        "they stay exempt next to an undocumented person excluded for status. "
        "They count next to someone still included without a TANF or SFA status when "
        "the adults' income is below the difference between the payment standards "
        "with and without that person. Last, they count in a family in which a "
        "business loss lowers somebody's earnings."
    )
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=74.08A.230",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0015",
        "https://www.dshs.wa.gov/income-special-types",
        "https://www.dshs.wa.gov/age-requirements",
    )
    defined_for = StateCode.WA

    def formula(person, period, parameters):
        # WAC 388-408-0015(1)(a): a student of 19 or 20 who can get SFA is in one
        # unit with a younger sibling who gets TANF. WAC 388-450-0070(2)(a)
        # leaves the wages of both out of cash assistance. The wages of a parent
        # count, so they stay in when the younger child could be the student's own.
        # They also stay in while it is open how much support counts next to SSI,
        # and where they make up for another error.
        older_student = person("wa_sfa_student_pathway_eligible", period)
        if np.any(older_student):
            older_student = (
                older_student
                & person.spm_unit("wa_tanf_demographic_eligible", period)
                & ~_may_have_own_child_in_unit(person, period)
                & ~_support_next_to_ssi_is_open(person, period, parameters)
                & ~_another_error_is_left(person, period, parameters)
            )
        return get_wa_pupil_wages_left_out(person, period, parameters) | (
            older_student & ~_is_unit_caretaker(person, period)
        )
