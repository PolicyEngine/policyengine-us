from policyengine_us.model_api import *


class vt_renter_credit_months_rented(Variable):
    value_type = int
    entity = TaxUnit
    label = "Reported months renting in Vermont for the renter credit"
    unit = "month"
    definition_period = YEAR
    defined_for = StateCode.VT
    documentation = (
        "Calendar months of the year in which the claimant rented a home in "
        "Vermont (Form RCC-146, line 7), from 0 to 12. The default, -1, means "
        "not reported: the credit then assumes a full year for anyone who "
        "paid rent. Only tax year 2025 uses this."
    )
    default_value = -1
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/154/06062",
        "https://tax.vermont.gov/sites/tax/files/documents/RCC-146-2025.pdf#page=1",
    )
