from policyengine_us.model_api import *


class tax_unit_dependent_paid_other_medical_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Other medical expenses paid by tax-unit dependents"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapB-partVII-sec213.htm",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=2",
    )
    documentation = (
        "The portion of the tax unit's other medical expenses paid by its "
        "dependents. Enter the out-of-pocket expenses on the people who "
        "received care as other_medical_expenses and this portion once on "
        "the tax unit. The default is zero because CPS ASEC identifies "
        "the patient but does not identify the payer. This amount is "
        "excluded when deriving the filers' Schedule A expenses."
    )
