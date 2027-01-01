from policyengine_us.model_api import *


class wi_net_operating_loss_carryforward(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin net operating loss carried into the year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = "https://www.revenue.wi.gov/DOR%20Publications/pb120.pdf"
    documentation = (
        "Enter the head's or spouse's positive Wisconsin balance, which may "
        "differ from the federal loss. Exclude expired losses (15 years) and "
        "include earlier excess business losses treated as carryforwards. "
        "No next-year balance is calculated."
    )
