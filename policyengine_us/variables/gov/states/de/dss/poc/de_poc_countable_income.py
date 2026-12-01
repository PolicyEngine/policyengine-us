from policyengine_us.model_api import *


class de_poc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware Purchase of Care countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=18",
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=19",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.income.countable_income
        person = spm_unit.members
        year = period.this_year
        student = person("is_in_k12_school", year) | person(
            "is_full_time_student", year
        )
        minor_student = student & (
            person("age", year) < p.student_earned_income_exclusion.age_limit
        )
        excluded_sources = p.student_earned_income_exclusion.sources
        countable_income = sum(
            where(
                minor_student & (source in excluded_sources), 0, person(source, period)
            )
            for source in p.sources
        )
        referred = person("de_poc_dfs_referred_child", period)
        other_child = person("de_poc_eligible_child", period) & ~referred
        # DSSM 11003.9.2 excludes income for DFS cases. In a mixed household
        # the ordinary case still tests the family's countable income.
        only_referred = spm_unit.any(referred) & ~spm_unit.any(other_child)
        return where(only_referred, 0, spm_unit.sum(countable_income))
