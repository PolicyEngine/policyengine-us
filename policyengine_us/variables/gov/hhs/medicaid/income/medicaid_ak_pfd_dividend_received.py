from policyengine_us.model_api import *


class medicaid_ak_pfd_dividend_received(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Regular Alaska dividends received in the Medicaid assessment month"
    documentation = (
        "When annual receipts include taxable Alaska energy relief and its "
        "timing is known, supply the regular dividend dollars received in "
        "the assessed month, including prior-year dividends. Exclude energy "
        "relief. The default of -1 uses the estimated regular portion of the "
        "combined payment in its receipt month."
    )
    default_value = -1
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)(1)"
