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
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wy.dfs.power.income.disregard
        # W.S. 42-2-103(e)(iv) reserves the larger disregard for married couples.
        marital_unit = spm_unit.members.marital_unit
        unit_ids = spm_unit.members_entity_id
        both_spouses_in_unit = (marital_unit.nb_persons() == 2) & (
            marital_unit.min(unit_ids) == marital_unit.max(unit_ids)
        )
        has_married_couple = spm_unit.any(both_spouses_in_unit)
        return where(has_married_couple, p.married_couple, p.individual)
