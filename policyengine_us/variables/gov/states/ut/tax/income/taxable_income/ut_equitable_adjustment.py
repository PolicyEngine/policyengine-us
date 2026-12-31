from policyengine_us.model_api import *


class ut_equitable_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Net equitable adjustment included in Utah taxable income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.UT
    documentation = (
        "Enter the net Utah Code 59-10-115 adjustment once, positive for an "
        "addition or negative for a subtraction. Utah taxable income includes "
        "this amount automatically. Exclude it from ut_other_additions and "
        "ut_other_subtractions."
    )
    reference = (
        "https://le.utah.gov/xcode/Title59/Chapter10/C59-10-S115_2016051020160510.pdf",
        # PDF pages 26-27
        "https://files.tax.utah.gov/tax/forms/drafts/tc-40inst.pdf#page=26",
    )
