from policyengine_us.model_api import *


class hi_tanf_payment_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Hawaii TANF recipient with payment withheld below the minimum"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=6"
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        payment = spm_unit("hi_tanf_payment_before_minimum", period)
        return (
            (not p.hhs.tanf.abolish_tanf)
            & spm_unit("takes_up_tanf_if_eligible", period.this_year)
            & (payment > 0)
            & (payment < p.states.hi.dhs.tanf.minimum_payment)
        )
