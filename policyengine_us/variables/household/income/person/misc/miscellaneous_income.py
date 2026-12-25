from policyengine_us.model_api import *


class miscellaneous_income(Variable):
    value_type = float
    entity = Person
    label = "Miscellaneous income"
    unit = USD
    documentation = (
        "Items of gross income without an input of their own. Leave out "
        "receipts that gross income excludes, such as qualified disaster "
        "relief payments (IRC 139(a))."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.61-14",
        "https://www.law.cornell.edu/uscode/text/26/139#a",
    )
