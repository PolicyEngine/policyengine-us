from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._cents import half_cents


class fl_tca(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida Temporary Cash Assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-220",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=33",
        # PDF pages 21, 30-31
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=21",
    )
    defined_for = "fl_tca_eligible"
    documentation = """
    The grant for a full month of assistance. Florida prorates the first
    month's grant from the date of eligibility and issues it even when it is
    below the $10 minimum. It also prorates the first month's increase when a
    person is added to the assistance group during a month (DCF
    2620.0300-.0310). This variable has no eligibility or add date, so it
    models neither.
    """

    def formula(spm_unit, period, parameters):
        # Per Florida Statutes 414.095(12) and FAC 65A-4.220
        p = parameters(period).gov.states.fl.dcf.tanf
        payment_standard = half_cents(spm_unit("fl_tca_payment_standard", period))
        countable_income = half_cents(spm_unit("fl_tca_countable_income", period))

        # Benefit = Payment Standard - Countable Income (bounded by the payment
        # standard when countable income is negative).
        benefit = min_(max_(payment_standard - countable_income, 0), payment_standard)

        # Drop fractional dollars only after computing the deficit in half
        # cents (FAC 65A-4.220(1), DCF 2420.0602).
        benefit = benefit // 200

        # Issue only grants that meet the minimum (DCF 2620.0111.01, Step 6).
        return where(benefit >= p.minimum_benefit, benefit, 0)
