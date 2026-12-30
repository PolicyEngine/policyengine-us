from policyengine_us.model_api import *


class ia_firsthome_iowa_earnings(Variable):
    value_type = float
    entity = Person
    label = "Iowa FirstHome Iowa account interest and earnings"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Interest and earnings received from the FirstHome Iowa program "
        "trust that are included in this person's federal taxable income."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=13",
        "https://revenue.iowa.gov/media/4687/download?inline#page=72",
    )
