from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_monthly_joint_claim,
)


def _ma_state_supplement_rate(person, period, parameters, claim_size):
    """Look up one recipient's rate by living arrangement and claim size."""
    living_arrangement = person.household("ma_state_living_arrangement", period)
    # 106 CMR 327.220(C) and (E) identify arrangements C and F by
    # the federal one-third reduction and Medicaid's share of care.
    # These circumstances can differ between members of one household.
    federal = person("ssi_federal_living_arrangement", period)
    state = living_arrangement.possible_values
    another = federal == federal.possible_values.ANOTHER_PERSONS_HOUSEHOLD
    medicaid = (federal == federal.possible_values.MEDICAL_TREATMENT_FACILITY) & person(
        "ssi_medicaid_pays_majority_of_care", period
    )
    arrangement = state.encode(
        select(
            [another, medicaid],
            [state.HOUSEHOLD_OF_ANOTHER.index, state.MEDICAID_FACILITY.index],
            default=living_arrangement,
        )
    )
    p = parameters(period).gov.states.ma.dta.ssp
    amounts = p.amount[arrangement]
    blind = person("is_blind", period.this_year)
    disabled = person("is_ssi_disabled", period.this_year)
    # The 2026 SLA E footnote treats blind rest home residents as
    # disabled too. Apply the highest qualifying rate before averaging.
    also_disabled = (
        p.blind_rest_home_disabled_category & blind & (arrangement == state.REST_HOME)
    )
    categories = person("ssi_category", period.this_year).possible_values
    qualifying_categories = (
        (categories.AGED, person("is_ssi_aged", period.this_year)),
        (categories.BLIND, blind),
        (categories.DISABLED, disabled | also_disabled),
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
    reference = (
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=5",
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=7",
        "https://www.mass.gov/doc/federal-and-state-payment-levels-for-calendar-year-cy-2026/download#page=1",
    )

    def formula(person, period, parameters):
        joint_claim = _ssi_monthly_joint_claim(person, period)
        claim_size = where(joint_claim, "2", "1")
        rate = _ma_state_supplement_rate(person, period, parameters, claim_size)

        # For joint claims, average the two spouses' rates, even when a
        # default marital unit also contains another adult.
        couple_amount = _ssi_couple_total(person, period.this_year, rate)
        return where(joint_claim, couple_amount / 2, rate)
