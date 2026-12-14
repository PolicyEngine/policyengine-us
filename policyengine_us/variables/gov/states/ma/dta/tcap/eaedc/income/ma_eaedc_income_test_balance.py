from policyengine_us.model_api import *


def _cent_rounded_balance(standard, net_income):
    # Compare and pay from the same whole-cent amounts despite float32 storage.
    standard_cents = np.rint(standard.astype(np.float64) * 100)
    income_cents = np.rint(net_income.astype(np.float64) * 100)
    return (standard_cents - income_cents) / 100


class ma_eaedc_income_test_balance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance less countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=61",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/EAEDC_Benefit_Determination.htm",
    )

    def formula(spm_unit, period, parameters):
        standard = spm_unit("ma_eaedc_standard_assistance", period)
        net_income = spm_unit("ma_eaedc_net_income", period)
        arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        rest_home = arrangement == arrangement.possible_values.E

        return where(
            rest_home,
            _cent_rounded_balance(standard, net_income),
            standard - net_income,
        )

    def formula_2025_04_01(spm_unit, period, parameters):
        standard = spm_unit("ma_eaedc_standard_assistance", period)
        net_income = spm_unit("ma_eaedc_net_income", period)
        return _cent_rounded_balance(standard, net_income)
