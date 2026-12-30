from policyengine_us.model_api import *


class medicaid_child_buy_in_determination_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Month of child Medicaid buy-in determination in the current year"
    documentation = (
        "Month number of the approval. Zero means the case is continuing from the "
        "prior year. For Texas retroactive premiums before application, provide "
        "the actual monthly premium directly."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7300-premium-due-dates",
    )

    def formula(person, period, parameters):
        return 0
