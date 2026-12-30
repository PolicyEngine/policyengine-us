from policyengine_us.model_api import *


class takes_up_medicaid_buy_in(Variable):
    value_type = bool
    entity = Person
    label = "Elects working disabled Medicaid Buy-In coverage for this month"
    documentation = (
        "Applies only to a person taking up Medicaid in the Buy-In category. "
        "By default they purchase every eligible month. Enter false for "
        "months of coverage declined, including unpurchased backdated months. "
        "An answer carries forward, so enter true again when coverage starts."
    )
    definition_period = MONTH
    default_value = True
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        # PDF pages 33-35,42,53
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
    )
