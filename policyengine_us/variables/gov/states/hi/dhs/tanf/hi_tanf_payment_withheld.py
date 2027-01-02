from policyengine_us.model_api import *


class hi_tanf_payment_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Hawaii TANF recipient whose payment is below the minimum"
    definition_period = MONTH
    # HAR 17-680-7(d)-(e), PDF pages 5-6. The family is still a recipient.
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=5"
    )
    defined_for = "hi_tanf_eligible"

    def formula(spm_unit, period, parameters):
        if parameters(period).gov.hhs.tanf.abolish_tanf:
            return False
        income = spm_unit("hi_tanf_countable_income", period)
        standard = spm_unit("hi_tanf_payment_standard", period)
        takes_up = spm_unit("takes_up_tanf_if_eligible", period.this_year)
        payment = standard - income
        minimum = parameters(period).gov.states.hi.dhs.tanf.minimum_payment
        return takes_up & (payment > 0) & (payment < minimum)
