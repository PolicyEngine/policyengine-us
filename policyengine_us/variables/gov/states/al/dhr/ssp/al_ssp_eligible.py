from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.al.dhr.ssp._al_ssp_award import (
    al_ssp_award,
)


def _ssi_linked_eligibility(person, period, payment_category, receives_ssi):
    values = payment_category.possible_values
    requires_waiver_and_snf = (
        (payment_category == values.IHC_LEVEL_A)
        | (payment_category == values.IHC_LEVEL_B)
        | (payment_category == values.FOSTER_CARE)
    )
    waiver_and_snf_qualified = person(
        "al_receives_elderly_disabled_medicaid_waiver", period
    ) & person("al_meets_snf_criteria", period)
    return (
        person("is_ssi_eligible", period)
        & receives_ssi
        & (payment_category != values.NONE)
        & (payment_category != values.CEREBRAL_PALSY)
        & (~requires_waiver_and_snf | waiver_and_snf_qualified)
    )


class al_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP eligible"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = (
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=9",
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=19",
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=20",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=103",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=10",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=11",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=90",
    )

    def formula(person, period):
        payment_category = person("al_ssp_payment_category", period)
        receives_ssi = person("uncapped_ssi", period) > 0
        grandfathered = person("al_ssp_grandfathered", period)
        return _ssi_linked_eligibility(
            person, period, payment_category, receives_ssi
        ) | (
            grandfathered & (payment_category != payment_category.possible_values.NONE)
        )

    # The modeled supplement amounts start in January 1995.
    def formula_1995_01_01(person, period, parameters):
        category = person("al_ssp_payment_category", period)
        standard = parameters(period).gov.states.al.dhr.ssp.amount[category]
        return al_ssp_award(person, period, parameters, category, standard) > 0
