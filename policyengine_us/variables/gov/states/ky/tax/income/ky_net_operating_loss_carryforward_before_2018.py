from policyengine_us.model_api import *


class ky_net_operating_loss_carryforward_before_2018(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Kentucky net operating loss carried forward from before 2018"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://revenue.ky.gov/Forms/Schedule%20KNOL%20(2025).pdf#page=2"
    documentation = (
        "Enter the head's or spouse's full Kentucky loss balance from before "
        "2018 at the start of the year as a positive amount. It may differ "
        "from the federal balance. Exclude losses past the 20-year limit. "
        "The model does not calculate the balance for next year."
    )
