from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_countable_earned_income import (
    countable_earned_income,
)


class wa_sfa_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington State Family Assistance countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0165",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170",
    )

    def formula(spm_unit, period, parameters):
        tanf_gross = spm_unit("wa_tanf_gross_earned_income", period)
        sfa_gross = spm_unit("wa_sfa_gross_earned_income", period)
        disregard = parameters(
            period
        ).gov.states.wa.dshs.tanf.income.deductions.earned_income_disregard

        earned = countable_earned_income(sfa_gross, disregard)
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        return where(
            sfa_gross == tanf_gross,
            spm_unit("wa_tanf_countable_income", period),
            earned + unearned,
        )
