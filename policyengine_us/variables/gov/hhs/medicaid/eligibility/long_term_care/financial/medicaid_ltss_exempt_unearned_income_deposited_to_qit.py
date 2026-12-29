from policyengine_us.model_api import *


class medicaid_ltss_exempt_unearned_income_deposited_to_qit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS already-exempt unearned income deposited to a QIT"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Subset of medicaid_ltss_unearned_income_deposited_to_qit consisting "
        "of receipts already excluded from Medicaid LTSS eligibility income "
        "(such as exempt interest or dividends in Texas or Florida, or "
        "long-term care insurance benefit payments in Colorado). Subtracted "
        "from gross QIT deposits before applying the QIT exclusion so "
        "already-exempt income cannot be deducted twice."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396p/#d-4-B",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
    )
