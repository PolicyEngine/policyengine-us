from policyengine_us.model_api import *


class ga_catastrophe_savings_account_taxable_distributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia catastrophe savings account taxable distributions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    min_value = 0
    documentation = (
        "Amounts from a catastrophe savings account that O.C.G.A. § 48-7-28.5 "
        "adds to Georgia income from 2026. Under (d)(3), when the year's "
        "distributions exceed the year's qualified catastrophe expenses, the "
        "distributions not used for those expenses are included, less the "
        "account's interest income. Under (e)(1), excess contributions that "
        "were deducted must be withdrawn and are included in the year of "
        "withdrawal. Under (e)(2), an inherited account is included in the "
        "income of the recipient other than a surviving spouse. Qualified "
        "catastrophe expenses are the homeowner's insurance deductible paid "
        "and uninsured repair costs to the primary residence after a "
        "catastrophic event that the Governor declared a disaster or "
        "emergency. The 2026 IT-511 booklet names no Schedule 1 line for this "
        "addition, and the schedule has no line of its own for it, which "
        "leaves Line 4, Other."
    )
    reference = (
        # O.C.G.A. § 48-7-28.5(a), (d)(3) and (e), HB 511 (2025) Sections 1-2, PDF pages 1-4
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-511/download#page=1",
        # PDF pages 26, 49
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=26",
    )
