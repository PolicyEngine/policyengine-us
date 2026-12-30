from policyengine_us.model_api import *


class miscellaneous_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Miscellaneous income"
    unit = USD
    documentation = (
        "Items of gross income without an input of their own. Leave out "
        "receipts that gross income excludes, such as qualified disaster "
        "relief payments (IRC 139(a)). Leave out jury pay turned over to an "
        "employer because it does not change adjusted gross income (IRC "
        "62(a)(13)). For a dependent, enter it in "
        "expenses_deducted_from_business_and_rental_income so the gross "
        "income test counts it."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.61-14",
        "https://www.law.cornell.edu/uscode/text/26/139#a",
    )
