from policyengine_us.model_api import *


class ga_hurricane_helene_disaster_relief_payments(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia Hurricane Helene agricultural disaster relief payments"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    min_value = 0
    documentation = (
        "Payments from a federal disaster relief or assistance grant program "
        "administered by Georgia or its instrumentalities or by the United "
        "States Department of Agriculture and established specifically to "
        "address agricultural losses from Hurricane Helene in 2024, to the "
        "extent they are included in federal adjusted gross income. Georgia "
        "subtracts them for tax years 2025 through 2029. This input only "
        "subtracts the payments; enter them in federal income too, for "
        "example in farm_operations_income. Do not include Farmer Bridge "
        "Assistance or Specialty Crop Farmers payments, which go in "
        "ga_farmer_bridge_and_specialty_crop_payments, or federal crop "
        "insurance proceeds, which go in "
        "ga_hurricane_helene_crop_insurance_proceeds for 2025. The 2026 "
        "IT-511 booklet names no Schedule 1 line "
        "for this subtraction, which leaves Line 12, Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-27(a)(11.3), HB 223 (2025) Section 2-1.
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-223/download#page=8",
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=25",
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=25",
    )
