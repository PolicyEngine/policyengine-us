from policyengine_us.model_api import *


class wy_power_earned_income_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER earned income disregard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=10",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/",
    )
    documentation = (
        "Monthly limit per eligible worker or jointly for a qualifying couple."
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wy.dfs.power.income.disregard
        # Wyoming POWER rules, Ch. 1 §9(a)(v)(B), require a child in common.
        has_married_couple = spm_unit("wy_power_has_qualifying_married_couple", period)
        return where(has_married_couple, p.married_couple, p.individual)
