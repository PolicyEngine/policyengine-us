from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ktap.income.ky_ktap_attributed_income import (
    attributed_income,
)


class ky_ktap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky K-TAP due to income"
    definition_period = MONTH
    reference = (
        # PDF pages 6, 8, 12-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6",
        # PDF pages 6, 8, 12-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=6",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ktap
        gross_earned = add(spm_unit, period, ["ky_ktap_gross_earned_income"])
        gross_unearned = spm_unit("ky_ktap_gross_unearned_income", period)
        gross_income = gross_earned + np.floor(gross_unearned + 0.5)
        # Section 4 counts the Section 7 surplus here. The grant also counts
        # it as unearned income under MS 2810.
        gross_income += np.floor(attributed_income(spm_unit, period, parameters) + 0.5)
        unit_size = spm_unit("ky_ktap_benefit_group_size", period)
        capped_size = np.clip(unit_size, 1, p.benefit.max_unit_size)
        gross_income_limit = p.eligibility.gross_income_limit[capped_size]
        return (unit_size > 0) & (gross_income <= gross_income_limit)
