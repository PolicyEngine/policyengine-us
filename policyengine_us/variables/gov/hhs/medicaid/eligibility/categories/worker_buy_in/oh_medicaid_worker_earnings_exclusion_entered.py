from policyengine_us.model_api import *


class oh_medicaid_worker_earnings_exclusion_entered(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid worker Ohio earnings exclusion explicitly reported"
    definition_period = MONTH
    documentation = "Identify a worker's own monthly report, including a reported zero."
