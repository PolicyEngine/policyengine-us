from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.chhs.wdp.eligibility._ca_wdp_annual_spousal_deeming import (
    ca_wdp_income_tests,
)


class ca_wdp_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "California 250 Percent Working Disabled Program income eligible"
    definition_period = YEAR
    documentation = (
        "Whether this person passes the California 250% Working Disabled "
        "Program net family income test. This first-pass model uses the "
        "applicant's income plus spouse income only when SSI spousal deeming "
        "applies or both spouses apply, and caps the FPL unit at the "
        "applicant plus spouse. What is left of the parents' income after "
        "SSI's allowances counts for an applicant under 18, unless a parent "
        "gets SSI/SSP or is in the program too."
    )
    reference = (
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC20338.pdf#page=1",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC2033820instr.pdf#page=2",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c01-26.pdf#page=8",
        "https://www.ecfr.gov/current/title-20/section-416.1161#p-416.1161(a)(10)",
        "https://www.ecfr.gov/current/title-20/section-416.1163",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        passes_250_percent, _ = ca_wdp_income_tests(person, period, parameters)
        return passes_250_percent
