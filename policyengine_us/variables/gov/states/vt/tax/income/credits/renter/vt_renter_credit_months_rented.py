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
        "Vermont (Form RCC-146, line 7), a whole number from 0 to 12. A "
        "fraction is cut down to the whole number below it. The default, -1, means "
        "not reported: the credit then assumes twelve months of renting, and "
        "its other rules still apply. Tax years from 2025 on use this."
    )
    default_value = -1
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/154/06062",
        "https://tax.vermont.gov/sites/tax/files/documents/RCC-146-2025.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        # The months belong to one year. A formula prevents an earlier year's
        # input from carrying forward to a year that reports nothing.
        return np.full(tax_unit.count, -1)
