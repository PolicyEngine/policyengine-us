from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.income.nm_works_countable_income import (
    floor_nm_works_countable_income,
)


class nm_works_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works net income eligible"
    definition_period = MONTH
    reference = (
        "https://www.srca.nm.gov/nmac/nmregister/xxxiv/08.102.500emeramend_xxxiv18.pdf#page=1",
        "https://www.srca.nm.gov/parts/title08/08.102.0520.html",
        "https://www.srca.nm.gov/parts/title08/08.102.0620.html",
        "https://www.srca.nm.gov/wp-content/uploads/attachments/08.102.0520.pdf#page=2",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("nm_works_countable_income", period)
        payment_standard = spm_unit("nm_works_maximum_benefit", period)
        return countable_income <= payment_standard

    def formula_2023_10_01(spm_unit, period, parameters):
        # 8.102.500.8(A)(2) requires net income below the standard of need.
        countable_income = spm_unit("nm_works_countable_income", period)
        payment_standard = spm_unit("nm_works_maximum_benefit", period)
        return countable_income < payment_standard

    def formula_2024_07_01(spm_unit, period, parameters):
        # 8.102.520.8(C) requires net income below the standard of need
        # (the payment standard).
        countable_income = floor_nm_works_countable_income(
            spm_unit("nm_works_countable_income", period)
        )
        payment_standard = spm_unit("nm_works_maximum_benefit", period)
        return countable_income < payment_standard
