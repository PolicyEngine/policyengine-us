from policyengine_us.model_api import *


class ks_medicaid_worker_turns_65_while_enrolled(Variable):
    entity = Person
    value_type = bool
    label = "Kansas Working Healthy participant reaches age 65 this month"
    definition_period = MONTH
    documentation = (
        "Report only the final eligible birthday month of a current participant."
    )
    reference = "https://khap.kdhe.ks.gov/KEESM/July_2026_Output/2000/2600/2664-Working-Healthy.htm"
    defined_for = StateCode.KS

    def formula(person, period, parameters):
        return False
