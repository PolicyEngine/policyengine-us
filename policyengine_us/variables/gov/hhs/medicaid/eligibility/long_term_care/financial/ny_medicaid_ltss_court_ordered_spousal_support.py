from policyengine_us.model_api import *


class ny_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    label = "New York Medicaid LTSS court-ordered spousal support"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = "Monthly court-ordered spousal support paid by a New York institutionalized spouse for a community spouse (floor under 42 U.S.C. § 1396r-5(d)(5) and 18 NYCRR § 360-4.10(b)(4))."
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.10"

    def formula(person, period, parameters):
        return 0
