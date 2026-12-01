from policyengine_core.periods import YEAR

from policyengine_us.entities import Person
from policyengine_us.model_api import Variable
from policyengine_us.tools.capital_loss_carryover import (
    UNENTERED_CAPITAL_LOSS_CARRYOVER,
)


class short_term_capital_loss_carryover_override(Variable):
    value_type = float
    entity = Person
    label = "Legacy short-term capital loss carryover entered for the year"
    definition_period = YEAR
    default_value = UNENTERED_CAPITAL_LOSS_CARRYOVER

    def formula(person, period, parameters):
        # Legacy aggregate overrides in Core are specific to their input year.
        return UNENTERED_CAPITAL_LOSS_CARRYOVER
