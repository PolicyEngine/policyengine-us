from policyengine_us.model_api import *


class ia_firsthome_iowa_contributions(Variable):
    value_type = float
    entity = Person
    label = "Iowa FirstHome Iowa account contributions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Contributions this person made during the tax year as a participant "
        "in the FirstHome Iowa program trust. Only contributions made on or "
        "after July 1, 2026 count. Include a contribution made by the return "
        "due date that the participant elects to treat as made on the last "
        "day of the tax year."
    )
    # PDF pages 6-7 (Iowa Code 12L.3(1)) and 13 (Iowa Code 422.7(46))
    reference = (
        "https://www.legis.iowa.gov/docs/acts/2026/CH1115.pdf#page=6",
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=13",
    )
