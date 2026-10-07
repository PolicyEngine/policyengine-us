from policyengine_us.model_api import *


class hi_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Hawaii interest deduction"
    unit = USD
    documentation = (
        "https://files.hawaii.gov/tax/forms/2022/n11ins.pdf#page=17\n"
        "https://files.hawaii.gov/tax/forms/2022/n11ins.pdf#page=32"  # total itemized deduction worksheet
    )
    definition_period = YEAR
    reference = (
        # HRS 235-2.3, as amended by Act 35 of 2026
        "https://data.capitol.hawaii.gov/sessions/session2026/bills/GM1135_.PDF",
        "https://files.hawaii.gov/tax/forms/2025/n11ins.pdf",
    )
    defined_for = StateCode.HI

    adds = [
        "investment_interest_expense",
        "deductible_mortgage_interest",
        "pre_tcja_mortgage_interest_adjustment",
    ]
