from policyengine_us.model_api import *


class or_tanf_citizenship_override_missing(Variable):
    value_type = bool
    entity = Person
    label = "Oregon TANF citizenship override omitted in a partially overridden year"
    definition_period = YEAR

    def formula(person, period):
        return np.zeros(person.count, dtype=bool)
