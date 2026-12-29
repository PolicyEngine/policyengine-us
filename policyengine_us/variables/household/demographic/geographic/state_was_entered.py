from policyengine_us.model_api import *


class state_was_entered(Variable):
    value_type = bool
    entity = Household
    label = "Internal record of whether the household's state was entered"
    definition_period = YEAR
    default_value = True
    hidden_input = True
    documentation = (
        "False for a household that gives no state for a year in which another "
        "household in the same situation gives one. The model stores its default "
        "state, California, for such a household, and sets this record when it "
        "reads the situation. A dataset or an array gives every household a "
        "state, so there this stays true. When the model leaves a situation "
        "with a state axis unchanged, it sets no record and counts a household "
        "with no state for a year as living in California that year."
    )
