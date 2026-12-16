from policyengine_us.model_api import *


class takes_up_early_head_start_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether an eligible person takes up Early Head Start"
    documentation = (
        "This flag defaults to true. On a dataset run, early_head_start uses "
        "it only when the dataset supplies it, for that year or an earlier "
        "one, or when "
        "gov.simulation.assume_full_early_head_start_take_up_if_missing is on. "
        "A reform that gives this flag a formula must turn that switch on too."
    )
    definition_period = YEAR
    default_value = True
