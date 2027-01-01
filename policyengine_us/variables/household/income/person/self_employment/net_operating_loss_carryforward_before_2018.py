from policyengine_us.model_api import *


class net_operating_loss_carryforward_before_2018(Variable):
    value_type = float
    entity = Person
    label = "Net operating loss carried into the year from before 2018"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s172/#b-1-A"
    documentation = (
        "Enter the full positive balance carried into this year for the head "
        "or spouse who incurred it in tax years beginning before 2018. "
        "Exclude losses over 20 years old. Include amounts beyond this year's "
        "income. Enter the balance each year because it is not rolled forward."
    )
