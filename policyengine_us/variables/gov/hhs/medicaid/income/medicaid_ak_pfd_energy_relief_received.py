from policyengine_us.model_api import *


class medicaid_ak_pfd_energy_relief_received(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Taxable Alaska energy relief received in the Medicaid assessment month"
    documentation = (
        "Actual taxable energy relief dollars received in the assessed month, "
        "including any prior-year payments. Exclude the regular dividend and "
        "any relief received in other months. Supply zero when no taxable "
        "relief was received. The default of -1 uses the timing estimate for "
        "the annual taxable relief. If timing is unknown, report both actual "
        "receipt amounts to use the assessed month's receipts."
    )
    default_value = -1
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=2"

    def formula(person, period, parameters):
        # A formula-backed default keeps this assessment fact from carrying
        # over or uprating from an earlier year.
        return person.filled_array(-1)
