from policyengine_us.model_api import *


class ca_ala_general_assistance_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Alameda County General Assistance"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=19"

    def formula(person, period, parameters):
        age_eligible = person("ca_ala_general_assistance_age_eligible", period)
        personal_property_eligible = person(
            "ca_ala_general_assistance_personal_property_eligible", period
        )
        immigration_status_eligible = person(
            "ca_ala_general_assistance_immigration_status_eligible", period
        )
        receives_ssi_or_ssp = (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | (person("ca_state_supplement_person", period) > 0)
        )
        # Every legal adult can apply (GA Regulations 9-3-4.1), also a grown child
        # on a parent's return. Entering false for a head or spouse bars them.
        year = period.this_year
        is_filer = person("is_tax_unit_head", year) | person("is_tax_unit_spouse", year)
        can_apply = person("is_tax_unit_head_or_spouse", year) | ~is_filer
        return (
            age_eligible
            & personal_property_eligible
            & immigration_status_eligible
            & ~receives_ssi_or_ssp
            & can_apply
        )
