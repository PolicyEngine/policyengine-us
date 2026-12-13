from policyengine_us.model_api import *


class care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Care expenses for a disabled adult dependent or spouse"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s21/#b-2"

    def formula(person, period, parameters):
        # Unlike childcare_expenses, we don't track a CCDF-style subsidy
        # program that reduces adult dependent/spousal care costs, so this
        # passes through the pre-subsidy amount.
        return person("pre_subsidy_care_expenses", period)
