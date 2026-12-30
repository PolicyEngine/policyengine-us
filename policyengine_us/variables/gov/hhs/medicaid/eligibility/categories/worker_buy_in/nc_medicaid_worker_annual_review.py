from policyengine_us.model_api import *


class nc_medicaid_worker_annual_review(Variable):
    entity = Person
    value_type = bool
    label = "North Carolina Health Coverage for Workers with Disabilities annual review month"
    definition_period = MONTH
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/MA-2180-HCWD-ADA-Approval.pdf#page=1"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        return False
