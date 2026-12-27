from policyengine_us.model_api import *


class premium_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Affordable Care Act Premium Tax Credit"
    documentation = (
        "One twelfth of the annual assigned_aca_ptc, which applies Marketplace "
        "take-up before the selected-plan premium cap. Use used_aca_ptc for "
        "the annual credit the tax unit receives."
    )
    unit = USD
    definition_period = MONTH

    adds = ["assigned_aca_ptc"]
