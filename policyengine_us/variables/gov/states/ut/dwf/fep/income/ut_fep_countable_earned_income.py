from policyengine_us.model_api import *


class ut_fep_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125",
    )
    defined_for = StateCode.UT

    def formula_1996_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.income.deductions
        after_work_expense = add(
            spm_unit, period, ["ut_fep_earned_income_after_work_expense"]
        )
        return after_work_expense * (1 - p.earned_income_disregard.rate)

    def formula_2009_03_01(spm_unit, period, parameters):
        fep = parameters(period).gov.states.ut.dwf.fep
        p = fep.income.deductions
        person = spm_unit.members
        after_work_expense = person("ut_fep_earned_income_after_work_expense", period)
        child = person("ut_fep_child_for_income", period)
        # Verified status at 18 already requires qualifying full-time education.
        at_limit = person("age_in_month", period) >= fep.eligibility.child_age_limit
        full_time = person("ut_fep_child_in_full_time_education", period)
        part_time = person("ut_fep_child_in_qualifying_part_time_education", period)
        work_hours = person("ut_fep_student_work_hours", period)
        zero_hours = person("ut_fep_student_worked_zero_hours", period)
        hours_known = (work_hours > 0) | ((work_hours == 0) & zero_hours)
        below_limit = work_hours < p.student_work_hours_limit
        eligible_part_time = part_time & hours_known & below_limit
        eligible_education = full_time | at_limit | eligible_part_time

        countable_earnings = spm_unit.sum(
            where(child & eligible_education, 0, after_work_expense)
        )
        return countable_earnings * (1 - p.earned_income_disregard.rate)
