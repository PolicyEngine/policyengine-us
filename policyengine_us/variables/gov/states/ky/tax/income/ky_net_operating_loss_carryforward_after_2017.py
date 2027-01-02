from policyengine_us.model_api import *


class ky_net_operating_loss_carryforward_after_2017(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Kentucky net operating loss carried forward from after 2017"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://revenue.ky.gov/Forms/Schedule%20KNOL%20(2025).pdf#page=2"
    documentation = (
        "Enter the head's or spouse's full Kentucky loss balance from after "
        "2017 at the start of the year as a positive amount. It may differ "
        "from the federal balance. Include prior excess business losses that "
        "Kentucky treats as carryforwards. The model does not calculate the "
        "balance for next year."
    )
