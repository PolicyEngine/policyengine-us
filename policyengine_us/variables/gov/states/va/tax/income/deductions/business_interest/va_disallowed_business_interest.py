from policyengine_us.model_api import *


class va_disallowed_business_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Business interest disallowed for federal purposes under IRC § 163(j)"
    documentation = (
        "Business interest expense the federal return disallows under IRC § 163(j) "
        "for the taxable year, as reported on federal Form 8990."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/"
    )
