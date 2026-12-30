from policyengine_us.model_api import *


class medicaid_worker_buy_in_working_entered(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid worker work status explicitly reported"
    definition_period = MONTH
    documentation = "Identify a worker's own monthly report, including a reported zero."
