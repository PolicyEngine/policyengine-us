from policyengine_us.model_api import *


class tx_mbi_exempt_resources(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In qualifying account balances already included in SSI countable resources"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-113",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-4100-special-mbi-resource-exclusions",
    )
