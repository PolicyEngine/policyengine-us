from policyengine_us.model_api import *


class nh_fanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross unearned income"
    definition_period = MONTH
    unit = USD
    reference = ("https://gc.nh.gov/rules/state_agencies/he-w600.html",)
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        # Current He-W 654.04(c)-(d). Earlier years were not checked.
        child = person("nh_fanf_dependent_child", period)
        ssi = where(child, 0, person("ssi", period))
        return person("tanf_gross_unearned_income", period) + ssi
