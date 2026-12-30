from policyengine_us.model_api import *


class fl_medicaid_worker_qualifying_waiver(Variable):
    entity = Person
    value_type = bool
    label = (
        "Florida worker with a developmental disability enrolled in a qualifying waiver"
    )
    definition_period = MONTH
    reference = "https://www.flsenate.gov/Laws/Statutes/2026/409.9041"
    defined_for = StateCode.FL
