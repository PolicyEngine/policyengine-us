from policyengine_us.model_api import *


class medicaid_child_buy_in_other_requirements_met(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Other child Medicaid buy-in conditions are met"
    documentation = (
        "Report false for unmet agency conditions, including disqualifying "
        "institutional residence, unpaid balances that bar coverage, or the Texas "
        "requirement to seek other benefits. Does not override the financial, "
        "disability or employer coverage tests."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-107",
    )
    default_value = True

    def formula(person, period, parameters):
        return True
