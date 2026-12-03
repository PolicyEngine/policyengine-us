from policyengine_us.model_api import *


class de_poc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware Purchase of Care countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.DE
    # PDF pages 18–20 (DSSM 11003.9.1–11003.9.3).
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=18"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dss.poc.income.countable_income
        person = spm_unit.members
        year = period.this_year
        student = (
            person("is_in_k12_school", year)
            | person("is_full_time_student", year)
            | person("is_part_time_college_student", year)
            | person("de_poc_has_other_student_enrollment", year)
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
        # Use tax-unit dependency to identify adult children in the SPM unit.
        # DSSM 11003.9.2–11003.9.3 counts parents and their children under 18.
        in_family_budget = person("is_child", year) | ~person(
            "is_tax_unit_dependent", year
        )
        family_income = spm_unit.sum(where(in_family_budget, countable_income, 0))
        return where(only_referred, 0, family_income)
