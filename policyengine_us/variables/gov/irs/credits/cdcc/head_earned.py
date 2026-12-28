from policyengine_us.model_api import *


class head_earned(Variable):
    value_type = float
    entity = TaxUnit
    label = "Head's earned income for dependent care"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        earnings = person("cdcc_earned_income", period)
        is_head = person("is_tax_unit_head", period)
        return tax_unit.sum(is_head * earnings)
