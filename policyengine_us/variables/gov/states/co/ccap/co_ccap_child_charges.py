from policyengine_us.model_api import *


class co_ccap_child_charges(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program charges for the child's care"
    documentation = "The child's child care and after-school charges, floored at zero."
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        childcare = person("co_ccap_childcare_charges", period)
        after_school = person("after_school_expenses", period, options=[DIVIDE])
        return max_(childcare + after_school, 0)
