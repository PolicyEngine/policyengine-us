from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.chhs.wdp.eligibility._ca_wdp_annual_spousal_deeming import (
    ca_wdp_income_tests,
)

# What ca_wdp_passed_income_tests adds up.
PASSES_250_PERCENT = 1
PASSES_SSI_SSP = 2


class ca_wdp_passed_income_tests(Variable):
    value_type = int
    entity = Person
    label = "California 250 Percent Working Disabled Program income tests passed"
    documentation = (
        "One for the 250 percent test, plus two for the SSI/SSP test. The two "
        "tests share a budget, so ca_wdp_income_eligible and "
        "ca_wdp_ssi_ssp_income_eligible both read this result."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC20338.pdf#page=1"

    def formula(person, period, parameters):
        passes_250_percent, passes_ssi_ssp = ca_wdp_income_tests(
            person, period, parameters
        )
        return passes_250_percent * PASSES_250_PERCENT + passes_ssi_ssp * PASSES_SSI_SSP
