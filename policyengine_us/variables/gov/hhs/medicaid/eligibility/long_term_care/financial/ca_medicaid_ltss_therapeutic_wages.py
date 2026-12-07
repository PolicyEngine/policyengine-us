from policyengine_us.model_api import *


class ca_medicaid_ltss_therapeutic_wages(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = 0
    label = "California Medi-Cal LTSS gross therapeutic wages"
    documentation = (
        "Monthly gross therapeutic earnings of a Medi-Cal LTC resident "
        "(22 CCR § 50605(a)(2)), adding min(70% of gross therapeutic earnings, "
        "70% of the 1-person noninstitutionalized maintenance need level [$600]) "
        "to the $35 personal and incidental needs allowance."
    )
    reference = ("https://www.law.cornell.edu/regulations/california/22-CCR-50605",)

    def formula(person, period, parameters):
        return person.empty_array()
