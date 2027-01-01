from policyengine_us.model_api import *


class ga_net_operating_loss_carryforward_after_2017(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Georgia net operating loss carried from after 2017"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = "https://rules.sos.ga.gov/gac/560-7-4"
    documentation = (
        "Enter the head's or spouse's positive Georgia balance from after "
        "2017, which may differ from the federal loss. Include earlier excess "
        "business losses treated as carryforwards. No next-year balance is calculated."
    )
