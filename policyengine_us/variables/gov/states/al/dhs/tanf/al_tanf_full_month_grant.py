from policyengine_us.model_api import *


class al_tanf_full_month_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama TANF full-month grant before non-financial eligibility rules"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=8",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=26",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        countable_income = spm_unit("al_tanf_countable_income", period)
        # Recover exact annual-cent/12 precision from float32 monthly storage
        # (preserving both direct monthly cent amounts and annual/12 repeating
        # decimals like $294.499167 and $294.495) before half-up whole-dollar
        # rounding per Ala. Admin. Code r. 660-2-2-.32 and DHR Manual §3115(D).
        countable_income_f64 = (
            np.round(countable_income.astype(np.float64) * 12, 2) / 12
        )
        rounded_income = np.floor(countable_income_f64 + 0.5)
        grant = min_(max_(payment_standard - rounded_income, 0), payment_standard)
        minimum_payment = parameters(period).gov.states.al.dhs.tanf.minimum_payment
        return where(grant >= minimum_payment, grant, 0)
