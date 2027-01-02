from policyengine_us.model_api import *


class ga_catastrophe_savings_account_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia catastrophe savings account interest"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    min_value = 0
    documentation = (
        "Interest earned by a catastrophe savings account kept within the "
        "limits of O.C.G.A. § 48-7-28.5 and included in federal adjusted "
        "gross income. Section 48-7-28.5(d)(2) exempts it from Georgia income "
        "tax from 2026. "
        "The 2026 IT-511 booklet names no Schedule 1 line for this "
        "subtraction, and the schedule has no line of its own for it, which "
        "leaves Line 12, Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-28.5(d)(2), HB 511 (2025) Sections 1-2, PDF pages 3-4
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-511/download#page=3",
        # PDF pages 9, 26, 49
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=9",
    )
