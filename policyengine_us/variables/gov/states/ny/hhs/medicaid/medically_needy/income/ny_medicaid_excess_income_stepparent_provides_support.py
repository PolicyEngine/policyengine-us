from policyengine_us.model_api import *


class ny_medicaid_excess_income_stepparent_provides_support(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid applicant receives support from a resident stepparent"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.3",
        # PDF pages 136-138
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/other-eligibility-requirements.pdf#page=136",
    )
