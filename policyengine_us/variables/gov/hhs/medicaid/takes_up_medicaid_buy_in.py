from policyengine_us.model_api import *


class takes_up_medicaid_buy_in(Variable):
    value_type = bool
    entity = Person
    label = "Elects working disabled Medicaid Buy-In coverage for this month"
    documentation = (
        "Applies only to a person taking up Medicaid in the Buy-In category. "
        "By default they purchase every eligible month. Enter false for "
        "months of coverage declined, including unpurchased backdated months."
    )
    definition_period = MONTH
    default_value = True
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://medicaid.ms.gov/wp-content/uploads/2025/12/Title-23-Part-105-FCC-Budgeting-Chapters-Effective-12.01.25.pdf#page=12",
    )
