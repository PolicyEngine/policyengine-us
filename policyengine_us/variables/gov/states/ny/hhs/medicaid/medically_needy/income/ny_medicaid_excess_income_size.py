from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy._family_budget import (
    family_budget,
)


class ny_medicaid_excess_income_size(Variable):
    value_type = int
    entity = Person
    label = "New York family Medicaid applicant budget size including one pregnancy addition"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.2",
        # PDF pages 136-138
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/other-eligibility-requirements.pdf#page=136",
    )

    def formula(person, period, parameters):
        size, _ = family_budget(person, period, parameters)
        return size
