from policyengine_us.model_api import *


class medicaid_ak_pfd_dividend_received(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Regular Alaska dividends received in the Medicaid assessment month"
    documentation = (
        "When annual receipts include taxable Alaska energy relief, supply "
        "the actual regular dividend dollars received in the assessed month "
        "if they differ from the scheduled amount, including any prior-year "
        "dividends. Exclude energy relief. The default of -1 uses the "
        "estimated regular portion of the combined payment in its receipt "
        "month when timing is known. If timing is unknown, report both "
        "actual receipt amounts to use the assessed month's receipts."
    )
    default_value = -1
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=2"

    def formula(person, period, parameters):
        # A formula-backed default keeps this assessment fact from carrying
        # over or uprating from an earlier year.
        return person.filled_array(-1)
