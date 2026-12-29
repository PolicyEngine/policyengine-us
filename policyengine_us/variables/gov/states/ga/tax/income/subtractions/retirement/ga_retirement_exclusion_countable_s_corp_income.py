from policyengine_us.model_api import *


class ga_retirement_exclusion_countable_s_corp_income(Variable):
    value_type = float
    entity = Person
    label = "Unearned S corporation income for the Georgia retirement exclusion"
    unit = USD
    definition_period = YEAR
    documentation = (
        "S corporation income or loss without material participation by the "
        "owner or the owner's spouse. Georgia counts it as unearned "
        "retirement income, outside the cap on earned income. Other S "
        "corporation income counts in "
        "ga_retirement_exclusion_countable_earned_income."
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

    def formula(person, period, parameters):
        # The S corporation part of partnership_s_corp_income. A combined
        # amount entered without its parts counts here too.
        s_corp_income = person("partnership_s_corp_income", period) - person(
            "partnership_income", period
        )
        without_participation = person(
            "ga_s_corp_income_without_material_participation", period
        )
        # Move no more than the S corporation income there is, and never
        # turn a profit into a loss or a loss into a profit.
        lower = min_(0, s_corp_income)
        upper = max_(0, s_corp_income)
        return min_(max_(without_participation, lower), upper)
