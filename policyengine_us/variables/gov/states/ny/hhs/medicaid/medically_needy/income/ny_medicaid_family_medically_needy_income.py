from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy._family_budget import (
    family_budget,
)


class ny_medicaid_family_medically_needy_income(Variable):
    value_type = float
    entity = Person
    label = "New York medically needy family countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.2",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.3",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        # PDF pages 119-120,133,136-138
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/other-eligibility-requirements.pdf#page=119",
        # PDF pages 46,105,109,113-114,118,153
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=46",
        # PDF pages 58,62,70,75
        "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58",
    )

    def formula(person, period, parameters):
        _, income = family_budget(person, period, parameters)
        return income
