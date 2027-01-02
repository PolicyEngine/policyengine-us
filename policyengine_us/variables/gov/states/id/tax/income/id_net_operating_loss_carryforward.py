from policyengine_us.model_api import *


class id_net_operating_loss_carryforward(Variable):
    value_type = float
    entity = Person
    label = "Idaho net operating loss carried into the year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022/"
    documentation = (
        "Enter the head's or spouse's positive Idaho balance, which may differ "
        "from the federal loss. Exclude expired losses (20 years) and include "
        "earlier excess business losses treated as carryforwards. No next-year "
        "balance is calculated."
    )
