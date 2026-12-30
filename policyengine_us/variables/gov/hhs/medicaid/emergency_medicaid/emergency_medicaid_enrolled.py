from policyengine_us.model_api import *


class emergency_medicaid_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Receives emergency Medicaid in the service month"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Requires use of emergency services without overlapping regular coverage. Recheck federal status when ordinary eligibility changes during the year. Emergency services do not confer full Medicaid enrollment or minimum essential coverage."

    def formula(person, period, parameters):
        used = person("takes_up_emergency_medicaid", period)
        if not used.any():
            return False
        return used & person("is_emergency_medicaid_eligible_monthly", period)
