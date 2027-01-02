from policyengine_us.model_api import *


class ga_catastrophe_savings_account_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia catastrophe savings account contributions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    min_value = 0
    documentation = (
        "Amounts contributed during the year to a catastrophe savings account "
        "under O.C.G.A. § 48-7-28.5, which Georgia subtracts from income from "
        "2026. Enter only contributions within the account's limit. Section "
        "48-7-28.5(c) limits the total contributed to the account, across "
        "years: $2,000 if the qualified deductible (the highest deductible of "
        "the homeowner's policy covering catastrophic event damage to the "
        "primary residence) is $1,000 or less; the lesser of twice the "
        "deductible and $25,000 if the deductible is larger; and $250,000 for "
        "a self-insured taxpayer, but no more than the primary residence's "
        "fair market value. A taxpayer may have one account, and a primary "
        "residence may have only one. "
        "The 2026 IT-511 booklet names no Schedule 1 line for this "
        "subtraction, and the schedule has no line of its own for it, which "
        "leaves Line 12, Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-28.5(b)-(d), HB 511 (2025) Sections 1-2, PDF pages 2-4
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-511/download#page=2",
        # PDF pages 9, 26, 49
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=9",
    )
