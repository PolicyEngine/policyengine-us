from policyengine_us.model_api import *


class ny_medicaid_excess_income_partnership_policyholder(Variable):
    value_type = bool
    entity = Person
    label = (
        "Meets the New York Medicaid Partnership policy minimum duration requirements"
    )
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58|58,62,70,75"
