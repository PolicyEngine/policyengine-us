from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import case_grant


class ca_ala_general_assistance(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alameda County General Assistance"
    definition_period = MONTH
    defined_for = "ca_ala_general_assistance_income_eligible"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=28"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance
        if not p.january_2019_rules_apply:
            base = spm_unit("ca_ala_general_assistance_base_amount", period)
            income = spm_unit("ca_ala_general_assistance_countable_income", period)
            return base - income
        person = spm_unit.members
        # Both spouses have the same grant even if only one has months left.
        counts = person("ca_ala_general_assistance_case_counts", period)
        return spm_unit.sum(counts * case_grant(person, period, parameters))
