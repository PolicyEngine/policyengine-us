from policyengine_us.model_api import *


class is_couple_inferred_from_ages(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "The model paired this couple by age alone"
    documentation = (
        "When a household comes without marital units, the model can take the two "
        "oldest adults of a tax unit for a couple. This is true if no input says that "
        "they are spouses: no spouse role, joint return or married family. The model "
        "sets it when it builds the household (tools/marital_units.py)."
    )
    definition_period = YEAR
