from policyengine_us.model_api import *


class ca_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    label = "California Medicaid LTSS family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = "Monthly dependent family member income allocation deducted in a California Medi-Cal long-term-care Share-of-Cost calculation under 22 CCR § 50563."
    reference = "https://www.law.cornell.edu/regulations/california/22-CCR-50563"

    def formula(person, period, parameters):
        return 0
