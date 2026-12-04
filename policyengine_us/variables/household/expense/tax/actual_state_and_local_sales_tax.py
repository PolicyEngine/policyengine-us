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
        "Filers who elect to deduct sales taxes instead of income taxes may "
        "deduct this actual amount in place of the optional sales tax table "
        "amount. Exclude sales taxes on items used in a trade or business."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/164#b_5_A",
        # Instructions for Schedule A, line 5a, "Actual Expenses".
        "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=3",
    )
