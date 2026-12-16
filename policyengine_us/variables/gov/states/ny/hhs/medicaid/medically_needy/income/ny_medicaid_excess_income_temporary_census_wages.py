from policyengine_us.model_api import *


class ny_medicaid_excess_income_temporary_census_wages(Variable):
    value_type = float
    entity = Person
    label = "Temporary Census Bureau earnings excluded by New York family Medicaid"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 58,62,70,75
        "https://healthweb-back.health.ny.gov/regulations/state_plans/status/coverage/approved/docs/app_2023-10-23_spa_23-01.pdf#page=58",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=105",
    )

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
