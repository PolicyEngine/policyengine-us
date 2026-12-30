from policyengine_us.model_api import *


class emergency_medicaid_cost(Variable):
    value_type = float
    entity = Person
    label = "Emergency Medicaid cost"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Covered service costs for emergency-only beneficiaries. Annual amounts sum qualifying service months."

    def formula(person, period, parameters):
        return person("emergency_medicaid_enrolled", period) * max_(
            person("emergency_medicaid_allowed_amount", period), 0
        )
