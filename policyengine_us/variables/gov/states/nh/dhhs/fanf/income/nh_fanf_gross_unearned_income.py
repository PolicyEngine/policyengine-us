from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_amount,
)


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

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        self.dtype = np.float64

    def formula(person, period, parameters):
        return fanf_amount(person("tanf_gross_unearned_income", period))

    def formula_2024_04_23(person, period, parameters):
        # He-W 654.04(c)-(d) counts SSI except for dependent children.
        child = person("nh_fanf_dependent_child", period)
        ssi = where(child, 0, fanf_amount(person("ssi", period)))
        return fanf_amount(person("tanf_gross_unearned_income", period)) + ssi
