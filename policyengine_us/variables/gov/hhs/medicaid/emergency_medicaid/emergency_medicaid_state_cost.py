from policyengine_us.model_api import *


class emergency_medicaid_state_cost(Variable):
    value_type = float
    entity = Person
    label = "State cost of emergency Medicaid"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = (
        "The state pays the remainder after the applicable federal match for the month."
    )

    def formula(person, period, parameters):
        return person("emergency_medicaid_cost", period) - person(
            "emergency_medicaid_federal_cost", period
        )
