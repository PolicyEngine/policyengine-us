from policyengine_us.model_api import *


class pr_exempt_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Puerto Rico income excluded or exempt from adjusted gross income"
    documentation = (
        "The filer's and spouse's income that Puerto Rico excludes or exempts "
        "from adjusted gross income. It raises the income-based limit on the "
        "home mortgage interest deduction and is not taxed. Enter the full "
        "amount: exempt income in other inputs, such as Social Security, is "
        "not added."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://hacienda.pr.gov/sites/default/files/inst_individuals_2023.pdf#page=23"
    )
