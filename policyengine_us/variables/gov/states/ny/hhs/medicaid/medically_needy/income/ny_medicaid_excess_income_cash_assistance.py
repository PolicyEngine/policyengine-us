from policyengine_us.model_api import *


class ny_medicaid_excess_income_cash_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Receives Family Assistance or Safety Net Assistance cash in New York"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 136-138
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/other-eligibility-requirements.pdf#page=136",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.2",
    )
