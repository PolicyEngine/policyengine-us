from policyengine_us.model_api import *
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    earnings_before_lsr,
)


class weekly_hours_worked_behavioural_response_substitution_elasticity(Variable):
    value_type = float
    entity = Person
    label = "behavioural response in weekly hours worked (substitution effect)"
    unit = "hour"
    definition_period = YEAR

    def formula(person, period, parameters):
        original = person("weekly_hours_worked_before_lsr", period)
        lsr = person("labor_supply_behavioral_response", period)
        if (lsr != 0).any():
            substitution_effect = person("substitution_elasticity_lsr", period)
        else:
            substitution_effect = np.zeros_like(original)
        original_earnings = earnings_before_lsr(person, period)

        lsr_relative_change = np.divide(
            substitution_effect,
            original_earnings,
            # Assign no LSR change to people with no original earnings to avoid dividing by zero.
            out=np.zeros_like(substitution_effect, dtype=np.float32),
            where=original_earnings != 0,
        )

        return original * lsr_relative_change
