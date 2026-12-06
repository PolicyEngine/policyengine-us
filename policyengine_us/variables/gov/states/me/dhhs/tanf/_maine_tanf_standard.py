from datetime import date

from policyengine_us.model_api import max_, min_, where


def maine_tanf_standard(spm_unit, period, parameters, schedule_name):
    p = parameters(period).gov
    tanf = p.states.me.dhhs.tanf
    schedule = tanf[schedule_name]
    unit_size = spm_unit("spm_unit_size", period.this_year)
    child_only_amounts = schedule.child_only_amount
    child_only = False

    # The available child-only rates begin in October 2021 (Rule 125A, PDF page 2).
    if period.start.date >= date(2021, 10, 1) and any(child_only_amounts):
        receives_ssi = spm_unit.members("receives_ssi", period) | (
            spm_unit.members("ssi", period) > 0
        )
        excluded = receives_ssi | spm_unit.members(
            "me_tanf_excluded_from_assistance_group", period
        )
        unit_size = unit_size - spm_unit.sum(excluded).astype(int)

        age = spm_unit.members("age", period.this_year)
        student = spm_unit.members("is_in_secondary_school", period)
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        # 22 M.R.S. § 3762(3)(B)(4) includes full-time secondary students
        # through age 21 in Maine's assistance program.
        adult = where(student, age > 21, age >= age_limit.non_student)
        removed_adult = spm_unit.any(adult & excluded)
        included_adult = spm_unit.any(adult & ~excluded)
        child_only = removed_adult & ~included_adult
    else:
        child_only_amounts = schedule.amount

    row = min_(max_(unit_size, 1), tanf.max_unit_size)
    base_amount = where(child_only, child_only_amounts[row], schedule.amount[row])
    extra_members = max_(unit_size - tanf.max_unit_size, 0)
    return where(
        unit_size > 0, base_amount + extra_members * schedule.additional_person, 0
    )
