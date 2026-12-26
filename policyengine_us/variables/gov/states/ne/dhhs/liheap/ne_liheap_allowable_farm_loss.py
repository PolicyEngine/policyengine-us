from policyengine_us.model_api import *


class ne_liheap_allowable_farm_loss(Variable):
    value_type = float
    default_value = 0
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Nebraska LIHEAP allowable farm loss before equipment gains"
    documentation = (
        "Enter the loss as a positive amount after adding back depreciation "
        "and other disallowed costs to Schedule F income, before equipment "
        "gains. Enter zero if no loss remains."
    )
    defined_for = StateCode.NE
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(b)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
