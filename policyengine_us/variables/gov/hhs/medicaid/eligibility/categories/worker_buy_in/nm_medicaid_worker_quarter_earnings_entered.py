from policyengine_us.model_api import *


class nm_medicaid_worker_quarter_earnings_entered(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid worker New Mexico quarter earnings explicitly reported"
    definition_period = MONTH
    documentation = "Identify a worker's own monthly report, including a reported zero."
