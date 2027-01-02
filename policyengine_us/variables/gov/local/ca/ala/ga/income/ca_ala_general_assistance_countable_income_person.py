from policyengine_us.model_api import *


class ca_ala_general_assistance_countable_income_person(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Alameda County General Assistance countable income for each person"
    defined_for = "in_ala"
    reference = (
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
        # GA Regulations 9-5-1.78, "The income of an SSI/SSP spouse".
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=31",
    )

    def formula(person, period, parameters):
        return income_from_sources(person, period, parameters)


def income_from_sources(person, period, parameters):
    p = parameters(period).gov.local.ca.ala.general_assistance.countable_income
    income = add(person, period, p.sources)
    # Remove each rental loss before combining the income of a couple.
    income = income - min_(person("rental_income", period), 0)
    receives_ssi_or_ssp = (
        (person("ssi", period) > 0)
        | person("receives_ssi", period)
        | (person("ca_state_supplement_person", period) > 0)
    )
    return income * ~receives_ssi_or_ssp
