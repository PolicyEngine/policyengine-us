from policyengine_us.model_api import *


class id_tafi_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable earned income"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 010.06, 125, 215.03, 252, PDF pages 6, 10, 16, 20.
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=16"
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.income.earned
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        return gross_earned * p.countable_rate

    def formula_2022_03_17(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.income.earned
        person = spm_unit.members
        year = period.this_year
        attends_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        is_child = person("is_child", year)
        heads_unit = person("is_household_head", year) | person(
            "is_tax_unit_head_or_spouse", year
        )
        # In a unit with only minors and no identified head, the oldest
        # members with a younger member stand in for minor parents.
        needs_head = spm_unit.project(~spm_unit.any(~is_child | heads_unit))
        age = person("age", year)
        oldest = age == spm_unit.project(spm_unit.max(age))
        has_younger_member = age > spm_unit.project(spm_unit.min(age))
        heads_unit = heads_unit | (needs_head & oldest & has_younger_member)
        exempt = is_child & attends_school & ~heads_unit
        gross_earned = person("tanf_gross_earned_income", period)
        return spm_unit.sum(where(exempt, 0, gross_earned)) * p.countable_rate
