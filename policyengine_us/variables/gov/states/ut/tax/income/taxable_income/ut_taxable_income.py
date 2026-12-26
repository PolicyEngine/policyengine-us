from policyengine_us.model_api import *


class ut_taxable_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Utah taxable income"
    unit = USD
    documentation = (
        "Utah taxable income includes the net equitable adjustment under "
        "Utah Code 59-10-115 in addition to the adjustments under 59-10-114."
    )
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = (
        "https://files.tax.utah.gov/tax/forms/2021/tc-40.pdf#page=1",
        "https://le.utah.gov/xcode/Title59/Chapter10/C59-10_1800010118000101.pdf#page=4",
        "https://files.tax.utah.gov/tax/forms/drafts/tc-40inst.pdf#page=10",
    )

    adds = ["ut_total_income", "ut_equitable_adjustment"]
    subtracts = ["ut_subtractions", "ut_state_tax_refund"]
