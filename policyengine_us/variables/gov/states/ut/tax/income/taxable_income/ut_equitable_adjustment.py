from policyengine_us.model_api import *


class ut_equitable_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Net equitable adjustment included in Utah taxable income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.UT
    documentation = (
        "Enter the net §59-10-115 adjustment already reflected in Utah taxable "
        "income. Use a positive amount for a net addition and a negative amount "
        "for a net subtraction. When computing Utah taxable income from its "
        "components, include the underlying amounts in ut_other_additions or "
        "ut_other_subtractions as applicable."
    )
    reference = (
        "https://le.utah.gov/xcode/Title59/Chapter10/C59-10-S115_2016051020160510.pdf"
    )
