from policyengine_us.model_api import *


class ga_non_georgia_municipal_bond_interest(Variable):
    value_type = float
    entity = Person
    label = "Municipal bond interest taxable in Georgia from other states"
    unit = USD
    definition_period = YEAR
    default_value = 0
    min_value = 0
    documentation = (
        "Portion of tax_exempt_interest_income from state or local bonds "
        "issued outside Georgia, net of the interest expense allowed on "
        "Georgia Form 500, Schedule 1, line 1. Include this amount in "
        "tax_exempt_interest_income too. Do not also enter it in "
        "ga_other_additions."
    )
    # 2025 IT-511, PDF pages 20, 47.
    reference = "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=20"
