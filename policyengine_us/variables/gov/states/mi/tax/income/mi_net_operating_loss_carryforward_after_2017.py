from policyengine_us.model_api import *


class mi_net_operating_loss_carryforward_after_2017(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Michigan net operating loss carried from after 2017"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/5674.pdf"
    documentation = (
        "Enter the head's or spouse's positive Michigan balance from after "
        "2017, which may differ from the federal loss. Include earlier excess "
        "business losses treated as carryforwards. No next-year balance is calculated."
    )
