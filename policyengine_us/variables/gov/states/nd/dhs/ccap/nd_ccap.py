from policyengine_us.model_api import *


class nd_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "North Dakota CCAP benefit amount"
    definition_period = MONTH
    defined_for = "nd_ccap_eligible"
    reference = "https://www.nd.gov/dhs/policymanuals/40028/40028.htm"

    def formula(spm_unit, period, parameters):
        # The benefit is the base subsidy (capped at billed expenses and net of
        # the co-payment) plus the additive QRIS step bonus and infant/toddler
        # bonus. The two bonuses are separate provider payments, so they are
        # not capped at the family's billed expenses and not reduced by the
        # co-payment (400-28-100-30).
        base_subsidy = spm_unit("nd_ccap_base_subsidy", period)
        person = spm_unit.members
        in_care = person("nd_ccap_child_in_payable_care", period)
        qris_step_bonus = spm_unit.sum(
            person("nd_ccap_qris_step_bonus", period) * in_care
        )
        infant_toddler_bonus = spm_unit.sum(
            person("nd_ccap_infant_toddler_bonus", period) * in_care
        )
        # A family on TANF can deduct its care costs instead (400-19-55-30-10).
        answer = spm_unit("nd_tanf_ccap_pays_for_care", period)
        pays_nothing = answer == answer.possible_values.PAYS_NOTHING
        benefit = base_subsidy + qris_step_bonus + infant_toddler_bonus
        return where(pays_nothing, 0, benefit)
