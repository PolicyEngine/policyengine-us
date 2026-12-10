from policyengine_us.model_api import *


class nh_education_tax_credit_qualified_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Hampshire approved scholarship contributions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://gc.nh.gov/rsa/html/V/77-G/77-G-1.htm",
        "https://gc.nh.gov/rsa/html/V/77-G/77-G-3.htm",
        "https://gc.nh.gov/rsa/html/V/77-G/77-G-5.htm",
    )
    documentation = (
        "Contributions approved for the education tax credit by the "
        "Department of Revenue Administration and supported by a scholarship "
        "receipt. Report these gifts in the applicable charitable donation "
        "categories as well."
    )
    defined_for = StateCode.NH
