from policyengine_us.model_api import *


class co_medicaid_ltss_prior_csra_award(Variable):
    value_type = float
    entity = Person
    label = "Colorado Medicaid LTSS prior intake CSRA award"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Previously established Colorado community spouse resource allowance "
        "awarded at initial eligibility under 10 CCR 2505-10 § 8.100.7.M.1. "
        "Used during continuing eligibility months to bound applicant-held "
        "protected resources awaiting transfer without recalculating the "
        "allowance against later community-spouse balances or later-year "
        "federal CSRA maximums. The default -1 means unspecified."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
    )
