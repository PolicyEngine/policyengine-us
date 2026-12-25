from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class taxpayer_has_tin(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Tax unit head or spouse has TIN"

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        has_tin = has_taxpayer_number(person, period)
        return tax_unit.any(head_or_spouse & has_tin)
