from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import case_total


class ca_ala_general_assistance_case_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Alameda County General Assistance countable income of the person's case"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = (
        # GA Regulations 9-4-1.1: the income of both spouses or partners.
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=27",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29",
    )

    def formula(person, period, parameters):
        income = person("ca_ala_general_assistance_countable_income_person", period)
        return case_total(person, period, income)
