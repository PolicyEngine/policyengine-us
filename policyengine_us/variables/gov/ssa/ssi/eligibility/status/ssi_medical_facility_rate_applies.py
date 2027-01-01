from policyengine_us.model_api import *


def _medicaid_pays_majority_in_facility(person, period):
    return person("ssi_lives_in_medical_treatment_facility", period) & person(
        "ssi_medicaid_pays_majority_of_care", period
    )


class ssi_medical_facility_rate_applies(Variable):
    value_type = bool
    entity = Person
    label = "Meets the SSI reduced medical facility rate requirements"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/STATUTE-86/pdf/STATUTE-86-Pg1329.pdf#page=139",
        "https://www.govinfo.gov/content/pkg/FR-1974-03-04/pdf/FR-1974-03-04.pdf#page=9",
        "https://www.ecfr.gov/current/title-20/section-416.414",
        "https://www.govinfo.gov/content/pkg/FR-1997-01-08/pdf/FR-1997-01-08.pdf#page=30",
    )

    def formula(person, period, parameters):
        return _medicaid_pays_majority_in_facility(person, period)

    def formula_1974_01_01(person, period, parameters):
        # The original statute required Title XIX payments for the person.
        return person("ssi_lives_in_medical_treatment_facility", period) & (
            person("ssi_medicaid_pays_for_care", period)
            | person("ssi_medicaid_pays_majority_of_care", period)
        )

    def formula_1974_03_01(person, period, parameters):
        # The first month ending after the March 4 majority rule took effect.
        return _medicaid_pays_majority_in_facility(person, period)

    def formula_1996_12_01(person, period, parameters):
        return person("ssi_lives_in_medical_treatment_facility", period) & (
            person("ssi_medicaid_pays_majority_of_care", period)
            | (
                (person("age_in_month", period) < 18)
                & person("ssi_private_insurance_helps_pay_majority_of_care", period)
            )
        )
