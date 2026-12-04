from policyengine_us.model_api import *


class major_purchase_sales_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "State and local general sales taxes paid on specified major purchases"
    unit = USD
    definition_period = YEAR
    documentation = (
        "State and local general sales taxes paid on the items the IRS specifies "
        "for line 7 of the sales tax deduction worksheet: a motor vehicle "
        "(including a leased one), an aircraft or boat, and a home, substantial "
        "addition or major renovation. Enter the amount the worksheet allows, "
        "for example tax on a motor vehicle at no more than the general sales "
        "tax rate. Filers who use the optional sales tax tables add this amount "
        "to the table amount."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/164#b_5_H",
        # Instructions for Schedule A: the sales tax deduction worksheet
        # (line 7) and the instructions for worksheet line 7.
        "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=6",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=6",
    )
