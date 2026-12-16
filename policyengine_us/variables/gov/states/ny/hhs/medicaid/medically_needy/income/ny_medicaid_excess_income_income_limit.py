from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.medically_needy._family_budget import (
    income_limit,
)


class ny_medicaid_excess_income_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Monthly New York medically needy family income limit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 1-2
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=1",
        # PDF pages 58,62,70,75
        "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58",
    )

    def formula(person, period, parameters):
        size = person("ny_medicaid_excess_income_size", period)
        return income_limit(person, period, parameters, size)
