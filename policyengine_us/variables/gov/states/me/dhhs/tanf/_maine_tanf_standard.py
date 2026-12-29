from policyengine_us.model_api import max_, min_, where
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


def maine_tanf_standard(spm_unit, period, parameters, schedule_name):
    p = parameters(period).gov
    tanf = p.states.me.dhhs.tanf
    member = spm_unit.members("me_tanf_is_assistance_unit_member", period)
    unit_size = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(
        ~member
    ).astype(int)
    child_only = False
    if tanf.child_only_chart_available:
        child_only = _is_child_only(
            spm_unit, period, p.hhs.tanf.cash.eligibility.age_limit, member
        )
    return chart_amount(tanf, tanf[schedule_name], unit_size, child_only)


def chart_amount(tanf, schedule, unit_size, child_only):
    row = min_(max_(unit_size, 1), tanf.max_unit_size)
    additional_members = max_(unit_size - tanf.max_unit_size, 0)
    amount = schedule.amount[row] + additional_members * schedule.additional_person

    if tanf.child_only_chart_available:
        child_only_amount = (
            schedule.child_only_amount[row]
            + additional_members * schedule.child_only_additional_person
        )
        amount = where(child_only, child_only_amount, amount)

    return where(unit_size > 0, amount, 0)


def chart_child(person, period, age_limit):
    year = period.this_year
    age = person("age", year)
    student = person("is_in_secondary_school", year)
    # 22 M.R.S. § 3762(3)(B)(4) includes full-time secondary students
    # through age 21 in Maine's assistance program.
    child = where(student, age <= 21, age < age_limit.non_student)
    # Rule 124A, II A(1): an identified parent aged 18 or older can
    # be the specified relative even while attending secondary school.
    parent = is_parent_of_child_in_spm_unit(person, year, child)
    return child & ~(parent & (age >= age_limit.non_student))


def _is_child_only(spm_unit, period, age_limit, member):
    """Whether the grant includes children but no caretaker of theirs."""
    year = period.this_year
    adult = ~chart_child(spm_unit.members, period, age_limit)
    adult_excluded = spm_unit.any(adult & ~member)
    adult_included = spm_unit.any(adult & member)

    # Rule 124A, Chapter II A(1) and E(3)(b): a minor who maintains a home is
    # the caretaker. If an adult is left out of the grant, that adult is.
    minor_caretaker = spm_unit.members(
        "is_tax_unit_head_or_spouse", year
    ) | spm_unit.members("me_tanf_minor_maintains_home", year)
    minor_caretaker_included = spm_unit.any(minor_caretaker & member)

    return ~adult_included & (adult_excluded | ~minor_caretaker_included)
