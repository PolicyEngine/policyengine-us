from policyengine_us.model_api import *


class ct_tfa_highest_disability_transport_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Highest vehicle equity in a vehicle needed for disability transport in Connecticut TFA"
    documentation = (
        "Report the largest nonnegative equity in any vehicle owned by the "
        "assistance unit and needed to transport a disabled assistance unit "
        "member. Omit separately exempt self-support vehicles. Use zero "
        "when no vehicle qualifies."
    )
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
