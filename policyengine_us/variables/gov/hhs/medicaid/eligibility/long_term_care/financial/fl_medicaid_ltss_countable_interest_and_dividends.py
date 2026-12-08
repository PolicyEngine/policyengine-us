from policyengine_us.model_api import *


class fl_medicaid_ltss_countable_interest_and_dividends(Variable):
    value_type = float
    entity = Person
    label = "Florida Medicaid LTSS countable interest and dividends"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest and dividends included in the investment-income "
        "leaves that remain countable for Florida Institutional Care Program "
        "eligibility under Fla. Admin. Code Ann. R. 65A-1.713(2)(e) and "
        "DCF ESS Manual §1840.1000 (for example, interest paid on an "
        "asset-excluded mortgage or land contract). The default assumes "
        "reported interest and dividends arise from countable or federally "
        "excluded resources that Florida excludes from the income cap. "
        "This is a subset of gross investment receipts, not additional income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
    )
