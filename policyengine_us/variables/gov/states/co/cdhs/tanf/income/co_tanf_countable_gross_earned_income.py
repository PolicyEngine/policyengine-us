from policyengine_us.model_api import *


class co_tanf_countable_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF countable gross earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO

    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=7731#page=54",
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=49",
    )

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.co.cdhs.tanf.income.earned
        return add(spm_unit, period, sources)

    def formula_2018(spm_unit, period, parameters):
        p = parameters(period).gov.states.co.cdhs.tanf.income
        person = spm_unit.members
        earnings = add(person, period, p.earned)
        dependent_child = person("is_child", period) | person(
            "co_tanf_is_older_dependent_student", period
        )
        secondary = person("is_in_secondary_school", period)
        full_time_college = person("is_full_time_college_student", period)
        part_time_college = person("is_part_time_college_student", period)
        in_school = secondary | full_time_college | part_time_college
        full_time_student = full_time_college | (
            secondary & person("is_full_time_student", period)
        )

        # Zero is the default for missing hours and cannot establish
        # part-time employment for a student reporting earnings.
        hours = person("weekly_hours_worked", period)
        part_time_worker = (hours > 0) & (hours < p.full_time_employment_hours)
        exempt = dependent_child & in_school & (full_time_student | part_time_worker)
        return spm_unit.sum(where(exempt, 0, earnings))
