from policyengine_us.model_api import *


class de_non_delaware_tax_refund_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Tax refunds in federal income that are not Delaware State income tax refunds"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE
    documentation = (
        "The part of salt_refund_income that is not a refund of Delaware State "
        "income tax, such as another state's income tax refund. Leave it at "
        "zero if the whole refund is from Delaware State income tax."
    )
    reference = "https://delcode.delaware.gov/title30/c011/sc02/index.html"
