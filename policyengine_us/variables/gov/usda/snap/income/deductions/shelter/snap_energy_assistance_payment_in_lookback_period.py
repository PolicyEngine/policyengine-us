from policyengine_us.model_api import *


class snap_energy_assistance_payment_in_lookback_period(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Reported annual energy assistance payment for the SNAP utility allowance"
    documentation = (
        "Annual dollar amount of a qualifying LIHEAP or similar energy assistance "
        "payment received by or on behalf of the household in the benefit month "
        "or the immediately preceding twelve months."
    )
    reference = "https://www.law.cornell.edu/uscode/text/7/2014#e_6_C_iv_I"
