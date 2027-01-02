from policyengine_us.model_api import *


class ca_ala_general_assistance_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Eligible for Alameda County General Assistance based on age requirements"
    defined_for = "in_ala"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=29"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # One adult's income doesn't lower the grant of another adult's case.
        counts = person("ca_ala_general_assistance_case_counts", period)
        income = person("ca_ala_general_assistance_case_income", period)
        return spm_unit.sum(counts * income)
