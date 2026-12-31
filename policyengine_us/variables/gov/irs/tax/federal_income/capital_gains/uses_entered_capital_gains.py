from policyengine_us.model_api import *


class uses_entered_capital_gains(Variable):
    value_type = bool
    entity = Person
    label = "Schedule D uses the person's entered capital gains total"
    definition_period = YEAR

    def formula(person, period, parameters):
        total = person("capital_gains", period)
        # Compare in storage precision. Another person's input can leave
        # this person's total at zero even when they supplied components.
        parts = person("short_term_capital_gains", period) + person(
            "long_term_capital_gains", period
        )
        return (total != 0) & (total != parts)
