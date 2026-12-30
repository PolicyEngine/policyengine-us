from policyengine_us.model_api import *


class takes_up_emergency_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Uses emergency Medicaid for covered care"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Monthly utilization is separate from ordinary Medicaid enrollment. A positive reported claim implies use unless the caller supplies a decision."

    def formula(person, period, parameters):
        return person("emergency_medicaid_allowed_amount", period) > 0
