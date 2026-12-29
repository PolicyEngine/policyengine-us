from policyengine_us.model_api import *


class ga_hurricane_helene_crop_insurance_proceeds(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia Hurricane Helene federal crop insurance proceeds"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    min_value = 0
    documentation = (
        "Federal crop insurance proceeds received for the destruction of or "
        "damage to crops due to Hurricane Helene in 2024, to the extent they "
        "are included in federal adjusted gross income. Georgia subtracts "
        "them for tax year 2025 only. This input only subtracts the proceeds; "
        "enter them in federal income too, for example in "
        "farm_operations_income. Do not include disaster relief or assistance "
        "grant payments, which go in "
        "ga_hurricane_helene_disaster_relief_payments. The 2025 IT-511 "
        "booklet names no Schedule 1 line for this subtraction, which leaves "
        "Line 12, Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-27(a)(11.4), HB 223 (2025) Section 2-1.
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-223/download#page=8",
        # 2025 IT-511, PDF pages 9 and 25 (Schedule 1 Subtractions, item 30).
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=9",
    )
