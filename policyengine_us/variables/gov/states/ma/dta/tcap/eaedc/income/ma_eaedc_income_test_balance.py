from policyengine_us.model_api import *


class ma_eaedc_income_test_balance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance less countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=61"

    def formula(spm_unit, period, parameters):
        standard = spm_unit("ma_eaedc_standard_assistance", period)
        net_income = spm_unit("ma_eaedc_net_income", period)
        arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        rest_home = arrangement == arrangement.possible_values.E

        # Use the same cent-rounded amounts for eligibility and the grant.
        standard_cents = np.rint(standard.astype(np.float64) * 100)
        income_cents = np.rint(net_income.astype(np.float64) * 100)
        return where(
            rest_home, (standard_cents - income_cents) / 100, standard - net_income
        )
