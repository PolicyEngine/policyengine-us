from policyengine_us.model_api import *


class medicaid_ltss_exempt_earned_income_deposited_to_qit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS already-exempt earned income deposited to a QIT"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Subset of medicaid_ltss_earned_income_deposited_to_qit consisting "
        "of earned receipts already excluded from Medicaid LTSS eligibility "
        "income (such as qualifying irregular or infrequent earned income in "
        "Florida under Fla. Admin. Code Ann. R. 65A-1.713(2)(b) and DCF ESS "
        "§1840.0103). Subtracted from gross earned QIT deposits before "
        "applying the QIT exclusion so already-exempt earned income cannot "
        "be deducted twice."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396p/#d-4-B",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=13",
    )
