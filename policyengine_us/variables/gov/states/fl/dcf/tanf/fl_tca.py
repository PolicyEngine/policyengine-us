from policyengine_us.model_api import *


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
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=21",
    )
    defined_for = "fl_tca_eligible"

    def formula(spm_unit, period, parameters):
        # Per Florida Statutes 414.095(12) and FAC 65A-4.220
        p = parameters(period).gov.states.fl.dcf.tanf
        payment_standard = spm_unit("fl_tca_payment_standard", period)
        countable_income = spm_unit("fl_tca_countable_income", period)

        # Benefit = Payment Standard - Countable Income (bounded by the payment
        # standard when countable income is negative).
        benefit = min_(max_(payment_standard - countable_income, 0), payment_standard)

        # A whole-dollar deficit can land just below the dollar in float32.
        # Use the payment standard's precision to account for the subtraction.
        next_dollar = np.ceil(benefit)
        within_float_precision = next_dollar - benefit <= np.spacing(payment_standard)

        # Drop cents from the deficit (DCF 2420.0602).
        benefit = where(within_float_precision, next_dollar, np.floor(benefit))

        # Issue only grants that meet the minimum (DCF 2620.0111.01, Step 6).
        return where(benefit >= p.minimum_benefit, benefit, 0)
