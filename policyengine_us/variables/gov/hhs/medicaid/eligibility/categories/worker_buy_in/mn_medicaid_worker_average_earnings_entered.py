from policyengine_us.model_api import *


class mn_medicaid_worker_average_earnings_entered(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid worker Minnesota average earnings explicitly reported"
    definition_period = MONTH
    documentation = "Identify a worker's own monthly report, including a reported zero."
