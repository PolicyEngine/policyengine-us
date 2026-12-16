from policyengine_us.model_api import *


class ma_medicaid_worker_supplemental_premium(Variable):
    entity = Person
    value_type = bool
    label = "MassHealth supplemental premium applies for other insurance"
    definition_period = MONTH
    reference = (
        "https://www.mass.gov/info-details/masshealth-premium-schedule-for-members"
    )
    defined_for = StateCode.MA
