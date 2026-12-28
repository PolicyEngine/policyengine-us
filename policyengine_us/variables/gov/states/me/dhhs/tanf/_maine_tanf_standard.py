from policyengine_us.model_api import max_, min_, where


def maine_tanf_standard(spm_unit, period, parameters, schedule_name):
    p = parameters(period).gov
    tanf = p.states.me.dhhs.tanf
    schedule = tanf[schedule_name]
    year = period.this_year
    unit_size = spm_unit("spm_unit_size", year)
    row = min_(unit_size, tanf.max_unit_size)
    additional_members = max_(unit_size - tanf.max_unit_size, 0)
    adult_included = (
        schedule.amount[row] + additional_members * schedule.additional_person
    )

    if not tanf.child_only_chart_available:
        return adult_included

    age = spm_unit.members("age", year)
    student = spm_unit.members("is_in_secondary_school", year)
    head_or_spouse = spm_unit.members("is_tax_unit_head_or_spouse", year)
    age_limit = p.hhs.tanf.cash.eligibility.age_limit
    is_child = age < where(student, age_limit.student, age_limit.non_student)
    is_child_only = spm_unit.all(is_child & ~head_or_spouse)
    child_only = (
        schedule.child_only_amount[row]
        + additional_members * schedule.child_only_additional_person
    )
    return where(is_child_only, child_only, adult_included)
