from policyengine_us.model_api import *


def receives_ssi(person, period):
    return (person("ssi_before_combined_limit", period) > 0) | person(
        "al_ssp_ssi_payment_suspended", period
    )


class al_ssp_non_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP closed-cohort recipient who fails only the SSI income test"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=10"

    def formula(person, period):
        category = person("al_ssp_payment_category", period)
        values = category.possible_values
        covered_care = (
            (category == values.IHC_LEVEL_A)
            | (category == values.IHC_LEVEL_B)
            | (category == values.FOSTER_CARE)
            | (category == values.CEREBRAL_PALSY)
        )
        return (
            covered_care
            & person("al_ssp_grandfathered", period)
            & person("is_ssi_eligible", period)
            & (person("uncapped_ssi_before_combined_limit", period) <= 0)
            & ~receives_ssi(person, period)
        )
