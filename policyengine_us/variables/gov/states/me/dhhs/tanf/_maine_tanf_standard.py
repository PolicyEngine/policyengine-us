from policyengine_us.model_api import max_, min_, where


def maine_tanf_standard(spm_unit, period, parameters, schedule_name):
    p = parameters(period).gov
    tanf = p.states.me.dhhs.tanf
    schedule = tanf[schedule_name]
    unit_size = spm_unit("spm_unit_size", period.this_year)

    if tanf.child_only_chart_available:
        excluded = (
            spm_unit.members("receives_ssi", period)
            | (spm_unit.members("ssi", period) > 0)
            | spm_unit.members("me_tanf_excluded_from_assistance_group", period)
        )
        unit_size = unit_size - spm_unit.sum(excluded).astype(int)

    row = min_(max_(unit_size, 1), tanf.max_unit_size)
    additional_members = max_(unit_size - tanf.max_unit_size, 0)
    amount = schedule.amount[row] + additional_members * schedule.additional_person

    if tanf.child_only_chart_available:
        child_only_amount = (
            schedule.child_only_amount[row]
            + additional_members * schedule.child_only_additional_person
        )
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        child_only = _is_child_only(spm_unit, period, age_limit, excluded)
        amount = where(child_only, child_only_amount, amount)

    return where(unit_size > 0, amount, 0)


def _is_child_only(spm_unit, period, age_limit, excluded):
    """Whether the grant includes children but no caretaker of theirs."""
    year = period.this_year
    age = spm_unit.members("age", year)
    student = spm_unit.members("is_in_secondary_school", year)
    # 22 M.R.S. § 3762(3)(B)(4) includes full-time secondary students
    # through age 21 in Maine's assistance program.
    adult = where(student, age > 21, age >= age_limit.non_student)
    adult_excluded = spm_unit.any(adult & excluded)
    adult_included = spm_unit.any(adult & ~excluded)

    # Rule 124A, Chapter II A(1) and E(3)(b): a minor who maintains a home is
    # the caretaker. If an adult is left out of the grant, that adult is.
    minor_caretaker = spm_unit.members(
        "is_tax_unit_head_or_spouse", year
    ) | spm_unit.members("me_tanf_minor_maintains_home", year)
    minor_caretaker_included = spm_unit.any(minor_caretaker & ~excluded)

    return ~adult_included & (adult_excluded | ~minor_caretaker_included)
