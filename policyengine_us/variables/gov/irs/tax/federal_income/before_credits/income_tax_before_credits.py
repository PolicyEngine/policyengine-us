from policyengine_us.model_api import *


class income_tax_before_credits(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "income tax before credits"
    unit = USD
    documentation = (
        "Total (regular + AMT) income tax liability before credits: "
        "income_tax_before_surtax, to which contributed surtax reforms add."
    )

    adds = ["income_tax_before_surtax"]
