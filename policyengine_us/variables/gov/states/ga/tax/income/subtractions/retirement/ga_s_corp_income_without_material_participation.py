from policyengine_us.model_api import *


class ga_s_corp_income_without_material_participation(Variable):
    value_type = float
    entity = Person
    label = "Georgia S corporation income without material participation"
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.GA
    documentation = (
        "Of this owner's s_corp_income, enter only the amount from businesses "
        "in which neither the owner nor their spouse materially participated. "
        "Enter zero if either participated in every business, or -1 if unknown. "
        "This classifies existing income and adds no gross income."
    )
    reference = (
        "https://dor.georgia.gov/document/booklet/2021-it-511-individual-income-tax-booklet/download#page=17",
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download#page=18",
        "https://dor.georgia.gov/document/document/2023-it-511-individual-income-tax-booklet/download#page=18",
        "https://dor.georgia.gov/document/document/2024-it-511-individual-income-tax-booklet/download#page=24",
        # PDF pages 24, 48
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=24",
        # Ga. Comp. R. & Regs. 560-7-4-.02(4)(b)1 counts S corporation income
        # as earned only with material participation by the taxpayer or spouse.
        "https://rules.sos.ga.gov/gac/560-7-4-.02",
        # 2026 Schedule 1, page 2, line 13: "Rental, Royalty, Partnership, S
        # Corp, etc." The 2026 instructions drop the line 2 sentence; the rule
        # above still applies.
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=50",
    )


class ga_retirement_exclusion_line_13_s_corp_income(Variable):
    value_type = float
    entity = Person
    label = "S corporation income on Georgia Schedule 1 line 13"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = ga_s_corp_income_without_material_participation.reference

    def formula_2021(person, period, parameters):
        amount = person("ga_s_corp_income_without_material_participation", period)
        s_corp = person("s_corp_income", period)
        # The combined amount can be supplied directly. Allow partnership
        # losses without counting partnership income as S corporation income.
        combined = person("partnership_s_corp_income", period)
        partnership = person("partnership_income", period)
        supported = (amount <= s_corp) & (partnership + amount <= combined)
        return where((amount > 0) & supported, amount, 0)
