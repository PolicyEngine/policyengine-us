from policyengine_us.model_api import *


class medicaid_cost_including_emergency(Variable):
    value_type = float
    entity = Person
    label = "Combined Medicaid cost including emergency-only care"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Use this total to include emergency-only claims alongside ordinary Medicaid costs. It does not change other programs that use full-benefit Medicaid enrollment."

    def formula(person, period, parameters):
        return person("medicaid_cost", period) + add(
            person, period, ["emergency_medicaid_cost"]
        )
