from policyengine_us.model_api import *


class has_reported_monthly_age(Variable):
    value_type = bool
    entity = Person
    label = "Monthly age reported"
    definition_period = MONTH
    hidden_input = True

    def formula(person, period, parameters):
        return False
