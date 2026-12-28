from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import case_total


class ca_ala_general_assistance_personal_property_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets property limit for Alameda County General Assistance"
    defined_for = "in_ala"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=23"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance.personal_property
        personal_property = person("personal_property", period.this_year)
        # GA Regulations 9-3-7.1: one limit for an individual or a family.
        case_property = case_total(person, period, personal_property)
        return round_to_cents(case_property) <= p.limit
