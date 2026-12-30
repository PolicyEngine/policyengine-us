from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._ia_separate_returns import (
    ia_separate_return_heads,
)


class ia_return_income_required(Variable):
    value_type = bool
    entity = Person
    label = "Iowa income calculation needed for this return"
    definition_period = YEAR
    reference = "https://www.legis.iowa.gov/docs/code/2024/422.5.pdf#page=1"
    hidden_input = True

    def formula(person, period, parameters):
        in_iowa = person.household("state_code", period) == StateCode.IA
        tax_unit = person.tax_unit.reference_entity
        paired = tax_unit.any(ia_separate_return_heads(tax_unit, period, parameters))
        return in_iowa | tax_unit.project(paired)
