from policyengine_us.model_api import *


class ga_s_corp_income_without_material_participation(Variable):
    value_type = float
    entity = Person
    label = "Georgia S corporation income without material participation"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    default_value = 0
    documentation = (
        "The part of s_corp_income, income or loss, from S corporations in "
        "which neither the owner nor the owner's spouse materially "
        "participates (IRC 469(h)). It is part of s_corp_income, not an "
        "amount on top of it. Georgia counts it as unearned retirement "
        "income (Schedule 1, page 2, Line 13) rather than as earned income "
        "under the $5,000 cap. The model moves no more than the S "
        "corporation income there is: the amount used lies between zero and "
        "s_corp_income."
    )
    reference = (
        # Ga. Comp. R. & Regs. 560-7-4-.02(4)(b)1.
        "https://rules.sos.ga.gov/gac/560-7-4-.02",
        # 2025 IT-511, Retirement Income Exclusion: "Trade or business income
        # from an S Corporation in which the taxpayer or their spouse
        # materially participated should be included on Line 2, not Line 13."
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=24",
        # 2026 IT-511, Schedule 1, Page 2, Line 13.
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=50",
    )
