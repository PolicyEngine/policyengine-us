from policyengine_us.model_api import *


class co_taxable_state_local_bond_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado-taxable state and local bond interest"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = (
        "Federally tax-exempt interest on state and local obligations that "
        "Colorado adds to federal taxable income, net of bond premium "
        "amortization and allocable deductions. This is the bond interest "
        "component of Form DR 0104 line 9 in 2025."
    )
    reference = (
        "https://leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=387",
        # PDF pages 10, 14 and 42: DR 0104 lines 9 and 36.
        "https://tax.colorado.gov/sites/tax/files/documents/Book104_2025.pdf#page=10",
    )
