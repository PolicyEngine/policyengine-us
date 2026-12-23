from policyengine_us.model_api import *


class oh_owf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF"
    unit = USD
    definition_period = MONTH
    defined_for = "oh_owf_eligible"
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-40"

    def formula(spm_unit, period, parameters):
        # Get payment standard for assistance group size
        payment_standard = spm_unit("oh_owf_payment_standard", period)

        # Get countable income (after all disregards)
        countable_income = spm_unit("oh_owf_countable_income", period)

        benefit = min_(max_(payment_standard - countable_income, 0), payment_standard)
        # Use whole cents in double precision. Float error could otherwise move
        # an exact grant across a bound or leave a fraction of a cent.
        grant = np.round(benefit.astype(np.float64), 2)
        # OAC 5101:1-23-40(E) prohibits payments in this interval.
        p = parameters(period).gov.states.oh.odjfs.owf.payment
        prohibited = (grant >= p.nonpayment_lower_bound) & (
            grant < p.nonpayment_upper_bound
        )
        return where(prohibited, 0, grant)
