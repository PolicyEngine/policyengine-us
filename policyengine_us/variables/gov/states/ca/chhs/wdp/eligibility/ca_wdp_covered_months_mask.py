from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.chhs.wdp.eligibility._ca_wdp_annual_spousal_deeming import (
    ca_wdp_income_tests,
)


class ca_wdp_covered_months_mask(Variable):
    entity = Person
    value_type = int
    label = "California WDP months satisfying work and both income tests"
    definition_period = YEAR
    defined_for = StateCode.CA
    documentation = (
        "Evaluate MC 338 and MC 338 A together once per year. Bit zero is "
        "January, bit eleven is December. The monthly indicator reads one bit "
        "to avoid repeating the annual spouse and parent worksheets 12 times."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/california/22-CCR-50193",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC20338.pdf#page=1",
        "https://www.law.cornell.edu/cfr/text/42/435.926",
    )

    def formula(person, period, parameters):
        return ca_wdp_income_tests(person, period, parameters, monthly_coverage=True)
