from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import case_total


class ca_ala_general_assistance_case_maximum(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Alameda County General Assistance maximum for the person's case"
    definition_period = MONTH
    defined_for = "ca_ala_general_assistance_eligible_person"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=28"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance.amount
        eligible = person("ca_ala_general_assistance_eligible_person", period)
        num_eligible = case_total(person, period, eligible)
        return where(num_eligible == 2, p.married, p.single)
