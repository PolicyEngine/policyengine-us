from policyengine_us.model_api import *


class ne_aabd_monthly_unearned_income(Variable):
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD Available unearned income"
    value_type = float
    unit = USD
    default_value = -1
    documentation = (
        "Enter the person's own available unearned income plus the part of a "
        "parent's, sponsor's or out-of-budget spouse's income that counts this "
        "month. Enter zero for none. A negative value leaves the amount unspecified."
    )
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=37"

    def formula(person, period):
        # A prior month's entry cannot establish this month's circumstances.
        return np.full(person.count, -1)
