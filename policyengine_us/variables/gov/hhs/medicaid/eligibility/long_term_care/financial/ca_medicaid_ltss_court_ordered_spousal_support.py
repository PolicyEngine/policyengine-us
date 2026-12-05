from policyengine_us.model_api import *


class ca_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    label = "California Medicaid LTSS court-ordered spousal support"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = "Monthly court-ordered spousal support paid by a California institutionalized spouse for a community spouse (floor under 42 U.S.C. § 1396r-5(d)(5) and 22 CCR § 50563)."
    reference = "https://www.law.cornell.edu/regulations/california/22-CCR-50563"

    def formula(person, period, parameters):
        return 0
