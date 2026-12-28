from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import spouse_in_case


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
        eligible = person("ca_ala_general_assistance_eligible_person", period)
        spouse = spouse_in_case(person, period)
        # The first of two eligible spouses stands for their case.
        spouse_stands = (spouse >= 0) & eligible[spouse]
        stands = eligible & ~(spouse_stands & (spouse < np.arange(person.count)))
        income = person("ca_ala_general_assistance_case_income", period)
        maximum = person("ca_ala_general_assistance_case_maximum", period)
        paid = stands & (income < maximum)
        return where(person.spm_unit.any(paid), paid, stands)
