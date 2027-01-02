from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    in_medicaid_facility,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_monthly_joint_claim,
)


def _ma_state_supplement_rate(person, period, parameters, claim_size):
    """Look up one recipient's rate by living arrangement and claim size."""
    living_arrangement = person.household("ma_state_living_arrangement", period)
    # 106 CMR 327.220(E): arrangement F is "a medical facility where Medicaid pays
    # more than 50% of the cost of care", wherever the rest of the household lives.
    # NOTE: an adult's facility still has to be entered for the household.
    child_in_facility = in_medicaid_facility(person, period) & (
        person("is_child", period.this_year) | (person("age_in_month", period) < 18)
    )
    living_arrangement = where(
        child_in_facility, "MEDICAID_FACILITY", living_arrangement.decode_to_str()
    )
    amounts = parameters(period).gov.states.ma.dta.ssp.amount[living_arrangement]
    categories = person("ssi_category", period.this_year).possible_values
    qualifying_categories = (
        (categories.AGED, person("is_ssi_aged", period.this_year)),
        (categories.BLIND, person("is_blind", period.this_year)),
        (categories.DISABLED, person("is_ssi_disabled", period.this_year)),
    )
    return np.maximum.reduce(
        [
            amounts[np.array([category] * person.count)][claim_size] * qualifies
            for category, qualifies in qualifying_categories
        ]
    )


class ma_maximum_state_supplement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts maximum State Supplement payment amount"
    unit = USD
    definition_period = MONTH
    defined_for = "is_ssi_eligible"

    def formula(person, period, parameters):
        joint_claim = _ssi_monthly_joint_claim(person, period)
        claim_size = where(joint_claim, "2", "1")
        rate = _ma_state_supplement_rate(person, period, parameters, claim_size)

        # For joint claims, average the two spouses' rates, even when a
        # default marital unit also contains another adult.
        couple_amount = _ssi_couple_total(person, period.this_year, rate)
        return where(joint_claim, couple_amount / 2, rate)
