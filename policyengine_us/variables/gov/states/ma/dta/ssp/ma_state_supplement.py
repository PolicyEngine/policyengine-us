from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class ma_state_supplement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts State Supplement payment amount"
    definition_period = MONTH
    defined_for = StateCode.MA
    exhaustive_parameter_dependencies = "gov.states.ma.dta.ssp"
    reference = (
        # PDF pages 8-9: payment standards and minimum monthly payment.
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=8",
    )

    def formula(person, period, parameters):
        uncapped_ssi = person("uncapped_ssi", period)
        reduction_after_ssi = max_(0, -uncapped_ssi)
        maximum_ss = person("ma_maximum_state_supplement", period)
        state_supplement = max_(0, maximum_ss - reduction_after_ssi)
        minimum_payment = parameters(period).gov.states.ma.dta.ssp.minimum_payment
        # Check exhaustion at the float32 precision of the combined
        # standard and the income used for the payment.
        federal_amount = person("ssi_amount_if_eligible", period)
        combined_standard = federal_amount + maximum_ss
        payment_income = federal_amount + reduction_after_ssi
        payment_precision = np.spacing(combined_standard) + np.spacing(payment_income)
        state_supplement = where(
            (minimum_payment > 0)
            & (combined_standard - payment_income <= payment_precision),
            0,
            state_supplement,
        )
        abd = person("is_ssi_aged_blind_disabled", period.this_year)
        meets_resource_test = person("meets_ssi_resource_test", period)
        eligible = abd & meets_resource_test
        joint_claim = person("ssi_claim_is_joint", period.this_year)
        couple_supplement = _ssi_couple_total(
            person, period.this_year, state_supplement
        )
        payment = where(
            joint_claim,
            couple_supplement / 2,
            state_supplement * eligible,
        )
        return where(payment > 0, max_(payment, minimum_payment), payment)
