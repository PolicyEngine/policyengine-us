from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import case_stands


class ca_ala_general_assistance_case_counts(Variable):
    value_type = bool
    entity = Person
    label = "The unit's Alameda County General Assistance includes the person's case"
    documentation = (
        "True for one adult of each case whose income is below its maximum. If the "
        "unit has no such case, true for one adult of each case with somebody "
        "eligible, so the unit's income test shows why it gets nothing."
    )
    definition_period = MONTH
    defined_for = "ca_ala_general_assistance_eligible_person"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=22"

    def formula(person, period, parameters):
        stands = case_stands(person, period)
        income = person("ca_ala_general_assistance_case_income", period)
        maximum = person("ca_ala_general_assistance_case_maximum", period)
        paid = stands & (income < maximum)
        return where(person.spm_unit.any(paid), paid, stands)
