from policyengine_us.model_api import *


class pa_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Pennsylvania TANF"
    unit = USD
    definition_period = MONTH
    defined_for = "pa_tanf_eligible"
    reference = (
        "https://www.pa.gov/agencies/dhs/resources/cash-assistance/tanf",
        "http://services.dpw.state.pa.us/oimpolicymanuals/cash/168_Determining_Eligibility_and_Payment_Amount/168.3_Computing_the_Monthly_Assistance_Payment_Amount.htm",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter183/s183.107.html",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.pa.dhs.tanf

        maximum_benefit = spm_unit("pa_tanf_maximum_benefit", period)
        countable_income = add(spm_unit, period, ["pa_tanf_countable_income"])
        base_grant = max_(maximum_benefit - countable_income, 0)
        # Cap benefit at maximum to prevent negative income
        # from inflating benefits above the maximum.
        base_grant = min_(base_grant, maximum_benefit)
        # Remove float32 noise while preserving half cents from the 50% disregard.
        base_grant = np.floor(np.round(base_grant.astype(np.float64), 3))
        base_grant = where(base_grant >= p.minimum_payment, base_grant, 0)
        reimbursement = spm_unit("pa_tanf_work_expense_reimbursement", period)
        return base_grant + reimbursement
