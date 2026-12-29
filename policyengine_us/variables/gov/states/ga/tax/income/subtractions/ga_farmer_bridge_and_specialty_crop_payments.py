from policyengine_us.model_api import *


class ga_farmer_bridge_and_specialty_crop_payments(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia Farmer Bridge Assistance and Specialty Crop Farmers payments"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    min_value = 0
    documentation = (
        "Payments received under the United States Department of "
        "Agriculture's Farmer Bridge Assistance Program or Assistance for "
        "Specialty Crop Farmers Program that are included in federal adjusted "
        "gross income. Georgia subtracts them from 2025. Count Farmer Bridge "
        "Assistance payments only for 2025 acres reported to the Department "
        "of Agriculture by December 19, 2025, and Specialty Crop Farmers "
        "payments only for 2025 acres reported to its Farm Service Agency by "
        "March 13, 2026. This input only subtracts the payments; enter them "
        "in federal income too, for example in farm_operations_income. "
        "The 2026 IT-511 booklet names no Schedule 1 line for this "
        "subtraction, and the schedule has no line of its own for it, which "
        "leaves Line 12, Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-27(a)(11.5)-(11.6), HB 1159 (2026) Section 3. SB 556
        # (2026) Section 5-2 adds a different paragraph (11.5) for out-of-state
        # 529 plans.
        "https://gov.georgia.gov/document/2026-signed-legislation/hb-1159/download#page=4",
        # PDF pages 9, 26, 49
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=9",
    )
