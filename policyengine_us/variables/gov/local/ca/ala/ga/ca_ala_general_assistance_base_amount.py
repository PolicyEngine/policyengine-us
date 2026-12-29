from policyengine_us.model_api import *


class ca_ala_general_assistance_base_amount(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alameda County General Assistance base amount"
    definition_period = MONTH
    defined_for = "ca_ala_general_assistance_eligible_person"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=28"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        counts = person("ca_ala_general_assistance_case_counts", period)
        maximum = person("ca_ala_general_assistance_case_maximum", period)
        return spm_unit.sum(counts * maximum)
