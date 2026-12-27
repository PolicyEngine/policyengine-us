from policyengine_us.model_api import *


class educator_expense_ald_person(Variable):
    value_type = float
    entity = Person
    label = "Educator expense deduction for each person"
    unit = USD
    documentation = (
        "Each person's educator expenses, capped at the per-educator limit of "
        "26 USC 62(a)(2)(D). This is the amount for the person's own return; "
        "educator_expense_ald adds the head's and spouse's amounts for the "
        "tax unit's return. Any positive educator_expense is taken to be an "
        "eligible educator's: kindergarten through grade 12 in every year, "
        "and early childhood from 2026. Both groups have the same cap."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s62/#a-2-D",
        "https://uscode.house.gov/us/usc/t26/s62/#d",
    )

    def formula(person, period, parameters):
        if not above_the_line(parameters, period, ["educator_expense_ald"]):
            return 0
        expenses = max_(0, person("educator_expense", period))
        cap = parameters(period).gov.irs.ald.educator_expense.cap
        return min_(expenses, cap)
