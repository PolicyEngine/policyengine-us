from policyengine_us.model_api import *


class ma_medicaid_worker_prior_hours(Variable):
    entity = Person
    value_type = int
    label = "Massachusetts paid work hours during the preceding six months"
    definition_period = MONTH
    reference = "https://www.mass.gov/doc/eligibility-operations-memo-23-19-updated-changes-to-masshealth-commonhealth-eligibility-for-seniors-0/download#page=1"
    defined_for = StateCode.MA
