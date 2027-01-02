from policyengine_us.model_api import *


class mi_net_operating_loss_carryforward_before_2018(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Michigan net operating loss carried from before 2018"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/5674.pdf"
    documentation = (
        "Enter the head's or spouse's positive Michigan balance from before "
        "2018, which may differ from the federal loss. Exclude losses past "
        "20 years. No next-year balance is calculated."
    )
