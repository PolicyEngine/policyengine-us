from policyengine_us.model_api import *


class ga_retirement_exclusion_countable_partnership_income(Variable):
    value_type = float
    entity = Person
    label = "Unearned partnership income for the Georgia retirement exclusion"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Partnership income that is not subject to self-employment tax. "
        "Georgia counts it as unearned retirement income, outside the cap on "
        "earned income. Partnership earnings subject to self-employment tax "
        "count in ga_retirement_exclusion_countable_earned_income instead."
    )
    reference = (
        # Ga. Comp. R. & Regs. 560-7-4-.02(4)(b)1.
        "https://rules.sos.ga.gov/gac/560-7-4-.02",
        # 2025 IT-511, Retirement Income Exclusion.
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=24",
        # 2026 IT-511, Schedule 1, Page 2, Line 13.
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=50",
    )
    defined_for = StateCode.GA

    adds = ["partnership_income"]
    subtracts = ["partnership_self_employment_net_earnings"]
