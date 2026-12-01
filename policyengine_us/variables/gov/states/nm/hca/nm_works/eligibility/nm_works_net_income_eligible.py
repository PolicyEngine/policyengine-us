from policyengine_us.model_api import *


class nm_works_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works net income eligible"
    definition_period = MONTH
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0520.html",
        "https://www.srca.nm.gov/parts/title08/08.102.0620.html",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("nm_works_countable_income", period)
        payment_standard = spm_unit("nm_works_maximum_benefit", period)
        return countable_income <= payment_standard

    def formula_2024_07_01(spm_unit, period, parameters):
        # 8.102.520.8(C) requires net income below the standard of need.
        countable_income = np.floor(spm_unit("nm_works_countable_income", period))
        payment_standard = spm_unit("nm_works_maximum_benefit", period)
        return countable_income < payment_standard
