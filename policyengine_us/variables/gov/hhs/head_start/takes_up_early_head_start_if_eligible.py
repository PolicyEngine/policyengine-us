from policyengine_us.model_api import *


class takes_up_early_head_start_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether an eligible person takes up Early Head Start"
    documentation = (
        "This flag defaults to true for household calculations. Dataset runs "
        "use a supplied flag, including one Core carries forward, or a "
        "formula that a reform gives it. With only the default, early_head_start "
        "returns zero unless gov.simulation.assume_full_early_head_start_take_up_if_missing "
        "is on. This zero means the model leaves Early Head Start unestimated "
        "and says nothing about actual spending."
    )
    definition_period = YEAR
    default_value = True
