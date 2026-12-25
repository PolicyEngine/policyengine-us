from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class co_tanf_countable_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF countable gross earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO

    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=4805#page=52",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=7731#page=54",
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=49",
    )

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.co.cdhs.tanf.income.earned
        return add(spm_unit, period, sources)

    # September 2012 edition: 2013 is the first fully documented calendar year.
    def formula_2013(spm_unit, period, parameters):
        p = parameters(period).gov.states.co.cdhs.tanf.income
        person = spm_unit.members
        earnings = add(person, period, p.earned)
        # A minor raising a child independently receives assistance as an adult.
        first, second = co_resident_parent_indices(person, period)
        residence = person("co_tanf_caretaker_residence", period)
        status = residence.possible_values
        lives_with_caretaker = (residence == status.YES) | (
            (residence == status.UNKNOWN) & ((first >= 0) | (second >= 0))
        )
        independent_parent = person("is_parent", period) & ~lives_with_caretaker
        minor = person("is_child", period) & ~independent_parent
        dependent_child = minor | person("co_tanf_is_older_dependent_student", period)
        secondary = person("is_in_secondary_school", period)
        full_time_college = person("is_full_time_college_student", period)
        part_time_college = person("is_part_time_college_student", period)
        in_school = secondary | full_time_college | part_time_college
        attendance = person("co_tanf_secondary_attendance", period)
        status = attendance.possible_values
        full_time_secondary = (attendance == status.FULL_TIME) | (
            (attendance == status.UNKNOWN) & person("is_full_time_student", period)
        )
        full_time_student = full_time_college | (secondary & full_time_secondary)

        # Zero is the default for missing hours and cannot establish
        # part-time employment for a student reporting earnings.
        hours = person("weekly_hours_worked", period)
        employment = person("co_tanf_student_employment", period)
        work = employment.possible_values
        inferred = (hours > 0) & (hours < p.full_time_employment_hours)
        not_full_time = (employment == work.NOT_FULL_TIME) | (
            (employment == work.UNKNOWN) & inferred
        )
        exempt = dependent_child & in_school & (full_time_student | not_full_time)
        return spm_unit.sum(where(exempt, 0, earnings))
