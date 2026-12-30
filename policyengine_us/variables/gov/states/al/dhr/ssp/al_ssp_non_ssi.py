from policyengine_us.model_api import *


def receives_ssi(person, period):
    return (person("ssi", period) > 0) | person("al_ssp_ssi_payment_suspended", period)


def qualifying_home_care(person, period, category):
    values = category.possible_values
    home_care = (
        (category == values.IHC_LEVEL_A)
        | (category == values.IHC_LEVEL_B)
        | (category == values.FOSTER_CARE)
    )
    # Sections 12010(C) and (D) apply to both continuing and specialized care.
    return (
        home_care
        & ~person("al_ssp_disqualified_care_provider", period)
        & ~person("al_ssp_home_care_payment_late", period)
    )


class al_ssp_non_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP closed-cohort recipient who fails only the SSI income test"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = (
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=10",
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=102",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=103",
    )

    def formula(person, period):
        category = person("al_ssp_payment_category", period)
        covered_care = qualifying_home_care(person, period, category) | (
            category == category.possible_values.CEREBRAL_PALSY
        )
        return (
            covered_care
            & person("al_ssp_grandfathered", period)
            & person("is_ssi_eligible", period)
            & (person("uncapped_ssi", period) <= 0)
            & ~receives_ssi(person, period)
        )
