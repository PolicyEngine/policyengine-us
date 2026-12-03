from policyengine_us.model_api import *


class ga_medicaid_ltss_countable_interest_and_dividends(Variable):
    value_type = float
    entity = Person
    label = "Georgia Medicaid LTSS countable monthly interest and dividends"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Portion of monthly interest and dividends that remains countable "
        "under Georgia ABD Medicaid Policy Manual Sections 2499 and 2504 "
        "(such as interest on installment contracts/notes, or total interest "
        "earned on excluded resources when it exceeds $20 per month). "
        "Interest and dividends earned on countable financial instruments "
        "(checking/savings accounts, CDs, stocks, mutual funds) are excluded "
        "in Georgia and should not be reported here."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2504/",
    )
