from policyengine_us.model_api import *


class mo_tanf_is_income_budget_member(Variable):
    value_type = bool
    entity = Person
    label = "Person whose income counts in the Missouri Temporary Assistance budget"
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        return person("mo_tanf_is_assistance_unit_member", period)

    def formula_2003_08_01(person, period, parameters):
        member = mo_tanf_is_income_budget_member.formula(person, period, parameters)
        status_eligible = person("mo_tanf_immigration_status_eligible", period)
        # Budget an excluded parent's income. Among otherwise included
        # adults, use the same parent presumption as assistance membership.
        parent = person("mo_tanf_is_parent_of_dependent_child", period.this_year)
        dependent_child = person("mo_tanf_dependent_child", period)
        non_parent_caretaker = person("mo_tanf_non_parent_caretaker", period)
        budget_parent = (parent | ~dependent_child) & ~non_parent_caretaker
        return member & (status_eligible | budget_parent)
