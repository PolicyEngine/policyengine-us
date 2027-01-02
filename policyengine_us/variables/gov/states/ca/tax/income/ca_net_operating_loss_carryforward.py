from policyengine_us.model_api import *


class ca_net_operating_loss_carryforward(Variable):
    value_type = float
    entity = Person
    label = "California net operating loss carried into the year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://www.ftb.ca.gov/forms/2025/2025-3805v-instructions.html"
    documentation = (
        "Enter the head's or spouse's positive California balance, which may "
        "differ from the federal loss. Exclude expired losses (20 years) and "
        "include earlier excess business losses treated as carryforwards. "
        "Declared disaster losses are exempt from suspension, but this input "
        "cannot distinguish them. No next-year balance is calculated."
    )
