from policyengine_us.model_api import *


class wi_medicaid_worker_excess_deposits(Variable):
    entity = Person
    value_type = float
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WI
    label = "Wisconsin MAPP verified excess Independence Account deposits at review"
    documentation = (
        "Enter once at renewal or reapplication with the review or initial "
        "month flag. Report total verified member deposits in the prior "
        "12 months less verified gross earnings over the same period. "
        "Exclude interest and do not subtract withdrawals. The current "
        "assessment ends at the next review or reapplication."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.4.htm",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.5.htm",
    )

    def formula(person, period, parameters):
        # Only the monthly assessment carries forward. A new review must
        # never use a deposit report from another certification period.
        return 0
