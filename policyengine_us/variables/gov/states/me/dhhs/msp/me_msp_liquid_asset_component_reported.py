from policyengine_us.model_api import *


class me_msp_liquid_asset_component_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    label = (
        "A liquid asset component was supplied alongside Maine MSP aggregate resources"
    )
    documentation = (
        "Internal marker for a reported account, stock or bond balance, including "
        "zero. Uses the same observation period as the underlying balances."
    )

    def formula(person, period, parameters):
        # Observations apply only at the reported date.
        return False
