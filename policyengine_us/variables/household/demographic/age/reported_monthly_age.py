from policyengine_us.model_api import *


class reported_monthly_age(Variable):
    value_type = float
    entity = Person
    label = "Reported age in years for a month"
    definition_period = MONTH
    hidden_input = True

    def formula(person, period, parameters):
        return 0
