from policyengine_us.model_api import *


class takes_up_early_head_start_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether an eligible person takes up Early Head Start"
    documentation = (
        "This flag defaults to true. On a dataset, early_head_start uses an "
        "exact input first. An earlier year's flag carries forward only when "
        "no reform gives the flag a formula for the requested year. For a "
        "monthly flag, Core reads December for the calendar year. To use a "
        "formula or default on a dataset, turn on "
        "gov.simulation.assume_full_early_head_start_take_up_if_missing."
    )
    definition_period = YEAR
    default_value = True
