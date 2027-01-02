from policyengine_us.model_api import *


class net_operating_loss_carryforward_after_2017(Variable):
    value_type = float
    entity = Person
    label = "Net operating loss carried into the year from after 2017"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s172/",
        "https://uscode.house.gov/us/usc/t26/s461/#l-2",
    )
    documentation = (
        "Enter the full positive balance carried into this year for the head "
        "or spouse who incurred it in tax years beginning after 2017. Include "
        "prior excess business losses and amounts beyond this year's limit. "
        "Enter the balance each year because it is not rolled forward."
    )
