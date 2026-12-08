from policyengine_us.model_api import *


class nontaxable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad Retirement benefits outside the filer's federal gross income"
    unit = USD
    definition_period = YEAR

    def formula(person, period, parameters):
        return max_(
            0,
            person("railroad_benefits", period)
            - person("taxable_railroad_benefits", period),
        )
