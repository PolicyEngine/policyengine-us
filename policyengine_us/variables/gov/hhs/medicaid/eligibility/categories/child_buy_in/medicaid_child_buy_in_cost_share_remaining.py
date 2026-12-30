from policyengine_us.model_api import *


class medicaid_child_buy_in_cost_share_remaining(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Remaining amount billable under the child buy-in cost-sharing limit"
    unit = USD
    documentation = (
        "Agency-determined remaining room under the family cap after creditable "
        "costs and earlier premiums. Supply zero when exhausted. A negative value "
        "indicates an unreported cap."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7900-cost-sharing",
    )
    default_value = -1

    def formula(person, period, parameters):
        return -1
