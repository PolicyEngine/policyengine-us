from policyengine_us.model_api import *


class me_msp_interest_bearing_bank_assets(Variable):
    value_type = float
    entity = Person
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    label = "Interest-bearing portion of Maine Medicare Savings Program bank assets"
    documentation = (
        "The portion of the person's reported bank_account_assets in accounts "
        "that earn interest, eligible for Maine's 2014–2023 savings disregard."
    )
    reference = "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ME/ME-19-0001_0.pdf"
