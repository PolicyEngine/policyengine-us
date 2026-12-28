from policyengine_us.model_api import *


class itemized_educator_expense_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Itemized educator expense deduction for each person"
    unit = USD
    documentation = (
        "Each person's educator expenses under 26 USC 67(g) less the amount "
        "deducted above the line. This is the amount for the person's own "
        "return; itemized_educator_expense_deduction adds the head's and "
        "spouse's amounts for the tax unit's return."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/67#g",
        # Itemized deductions exclude those allowable in arriving at AGI.
        "https://www.law.cornell.edu/uscode/text/26/63#d_1",
        # Publication 529 (December 2026), PDF pages 3-4
        "https://www.irs.gov/pub/irs-pdf/p529.pdf#page=3",
    )

    def formula_2026(person, period, parameters):
        expenses = max_(0, person("educator_expense", period))
        above_the_line = person("educator_expense_ald_person", period)
        itemized_only = max_(0, person("itemized_only_educator_expense", period))
        return max_(0, expenses - above_the_line) + itemized_only
