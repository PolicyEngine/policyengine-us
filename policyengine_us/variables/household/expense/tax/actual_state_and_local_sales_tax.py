from policyengine_us.model_api import *


class actual_state_and_local_sales_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Actual state and local general sales taxes paid"
    unit = USD
    definition_period = YEAR
    documentation = (
        "State and local general sales taxes, including compensating use taxes, "
        "that the tax unit paid during the year and can show with receipts. "
        "Count only tax charged at the general sales tax rate, except that tax "
        "on food, clothing, medical supplies and motor vehicles also counts "
        "when charged at a lower rate. Tax on a motor vehicle (including a "
        "leased one) charged above the general rate counts only up to the "
        "amount at the general rate. Subtract refunds of general sales taxes "
        "received during the year for purchases made that year. Exclude sales "
        "taxes on items used in a trade or business. Filers who elect to "
        "deduct sales taxes instead of income taxes may deduct this actual "
        "amount in place of the optional sales tax table amount."
    )
    reference = (
        # 26 U.S.C. 164(b)(5)(A) (election), (C) and (D) (general rate and
        # lower-rate items), (E) (compensating use taxes) and (F) (motor
        # vehicles above the general rate).
        "https://www.law.cornell.edu/uscode/text/26/164#b_5",
        # Instructions for Schedule A, line 5a, "Actual Expenses".
        "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=3",
    )
