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

        # Per OAC 5101:1-23-40: benefit = payment standard - countable income
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_2016_10_01(spm_unit, period, parameters):
        payment_standard = spm_unit("oh_owf_payment_standard", period)
        countable_income = spm_unit("oh_owf_countable_income", period)
        benefit = min_(max_(payment_standard - countable_income, 0), payment_standard)
        applied = spm_unit("oh_owf_application_date", period)
        start = np.datetime64(period.start.date, "D")
        in_month = applied.astype("datetime64[M]") == start.astype("datetime64[M]")
        enrolled = spm_unit("is_tanf_enrolled", period)
        days = parameters(period).gov.states.oh.odjfs.owf.proration_days
        # Count the application day, including one day for a return on the 31st.
        remaining = max_(days - (applied - start).astype(int), 1)
        payment = where(in_month & ~enrolled, benefit * remaining / days, benefit)
        # The minimum in paragraph (E) is about the amount for a whole month.
        withheld = spm_unit("oh_owf_grant_withheld", period)
        return where(withheld, 0, payment)
