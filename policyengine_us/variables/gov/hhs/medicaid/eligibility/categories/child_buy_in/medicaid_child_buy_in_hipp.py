from policyengine_us.model_api import *


class medicaid_child_buy_in_hipp(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Texas MBIC child receives state-paid premium assistance"
    documentation = (
        "State Health Insurance Premium Payment determination for the child's "
        "employer plan."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-115",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7400-premium-amounts",
    )

    def formula(person, period, parameters):
        return False
