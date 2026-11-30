from policyengine_us.model_api import *


DAYS_PER_WEEK = 7


class ma_eaedc_standard_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/lists/emergency-aid-to-the-elderly-disabled-and-children-eaedc-grant-calculation"

    def formula(spm_unit, period, parameters):
        n = spm_unit("spm_unit_size", period)
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        p1 = p.base[living_arrangement]
        pn = p.additional[living_arrangement]
        # Use double precision to avoid rounding each step of the conversion.
        daily_rate = spm_unit("ma_eaedc_rest_home_daily_rate", period).astype(
            np.float64
        )
        tafdc_eligible = spm_unit("ma_tafdc_eligible", period)
        rest_home_rate_applies = (
            living_arrangement == living_arrangement.possible_values.E
        ) & ~tafdc_eligible
        rest_home_amount = (
            max_(daily_rate, 0) * DAYS_PER_WEEK * p.rest_home_weeks_per_month
        )
        return p1 + pn * (n - 1) + where(rest_home_rate_applies, rest_home_amount, 0)
