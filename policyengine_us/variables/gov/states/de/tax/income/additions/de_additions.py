from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    payments_count_on_return,
)


class de_additions(Variable):
    value_type = float
    entity = Person
    label = "Delaware adjusted gross income additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        # The model can't work out the filing status before 2015.
        return person("de_other_additions", period)

    def formula_2015(person, period, parameters):
        eligible = payments_count_on_return(person.tax_unit.reference_entity, period)
        return where(eligible, person("de_other_additions", period), 0)
