from policyengine_us.model_api import *


class ut_fep_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 191, 211-212
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=191",
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.income.deductions
        after_work_expense = add(
            spm_unit, period, ["ut_fep_earned_income_after_work_expense"]
        )
        return after_work_expense * (1 - p.earned_income_disregard.rate)

    def formula_2019_06_01(spm_unit, period, parameters):
        p = parameters(period).gov
        person = spm_unit.members
        year = period.this_year
        after_work_expense = person("ut_fep_earned_income_after_work_expense", period)
        dependent = person("is_tax_unit_dependent", year)
        full_time_student = person("is_full_time_student", year)
        in_secondary_school = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        student_age_limit = p.hhs.tanf.cash.eligibility.age_limit.student
        minor = person("is_child", year) | (
            in_secondary_school & (person("age", year) < student_age_limit)
        )

        # The grant calculation excludes earnings of dependent full-time students.
        countable_earnings = spm_unit.sum(
            where(dependent & minor & full_time_student, 0, after_work_expense)
        )
        disregard_rate = (
            p.states.ut.dwf.fep.income.deductions.earned_income_disregard.rate
        )
        return countable_earnings * (1 - disregard_rate)
