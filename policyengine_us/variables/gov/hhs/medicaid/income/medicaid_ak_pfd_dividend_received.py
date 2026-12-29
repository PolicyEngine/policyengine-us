from policyengine_us.model_api import *


class medicaid_ak_pfd_dividend_received(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Regular Alaska dividends received in the Medicaid assessment month"
    documentation = (
        "Optional report of regular dividends received in this month, "
        "excluding energy relief. A value of -1 means unreported. Medicaid "
        "spreads the annual dividend over twelve months regardless of this "
        "entry. Use medicaid_ak_pfd_payment_timing for one-time relief."
    )
    default_value = -1
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)(1)"
