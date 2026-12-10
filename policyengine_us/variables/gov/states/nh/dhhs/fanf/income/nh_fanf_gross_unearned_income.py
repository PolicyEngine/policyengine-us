from policyengine_us.model_api import *


class nh_fanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross unearned income"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-80.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(person, period, parameters):
        return person("tanf_gross_unearned_income", period)

    def formula_2024_04_23(person, period, parameters):
        # He-W 654.04(c)-(d) counts SSI except for dependent children.
        child = person("nh_fanf_dependent_child", period)
        ssi = where(child, 0, person("ssi", period))
        return person("tanf_gross_unearned_income", period) + ssi
