from policyengine_us.model_api import *


class medicaid_child_buy_in_premium_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Child Medicaid buy-in premium is waived for the month"
    documentation = (
        "Report a waiver or a month outside the billing period, including federal "
        "cost-sharing exemptions, Colorado postpartum protection, Texas or "
        "Louisiana hardship, and any applicable premium holiday. Report "
        "eligibility termination separately."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-115",
    )

    def formula(person, period, parameters):
        return False
