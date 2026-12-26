from policyengine_us.model_api import *


class mo_tanf_is_income_budget_member(Variable):
    value_type = bool
    entity = Person
    label = "Person whose income counts in the Missouri Temporary Assistance budget"
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/"
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # DSS Manual 0210.005.10 excludes a parent who fails the citizenship
        # and immigration rules from the grant but budgets their income. The
        # income of any other excluded child is left out.
        member = person("mo_tanf_is_assistance_unit_member", period)
        status_eligible = person("mo_tanf_immigration_status_eligible", period)
        dependent_child = person("mo_tanf_dependent_child", period)
        parent = person("mo_tanf_is_parent_of_dependent_child", period.this_year)
        return member & (status_eligible | parent | ~dependent_child)
