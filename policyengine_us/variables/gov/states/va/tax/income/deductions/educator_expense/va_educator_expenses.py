from policyengine_us.model_api import *


class va_educator_expenses(Variable):
    value_type = float
    entity = Person
    label = "Virginia eligible educator expenses"
    unit = USD
    documentation = (
        "Eligible educator expenses that were neither reimbursed nor claimed "
        "as a deduction on the federal return. From 2026, a filer who "
        "itemizes on the federal return also claims the expenses above the "
        "above-the-line cap there, so leave those out. A filer who takes the "
        "federal standard deduction does not claim them, so enter them here. "
        "Defaults to zero."
    )
    definition_period = YEAR
    defined_for = StateCode.VA
    # Va. Code 58.1-322.03(18) excludes expenses claimed as a deduction on the
    # federal return: educator_expense_ald in every year and, for itemizers
    # from 2026, itemized_educator_expense_deduction. The baseline data do not
    # identify the unclaimed amount, so this is an explicit input that defaults
    # to $0 (as with the Ohio educator deduction).
    reference = "https://law.lis.virginia.gov/vacode/title58.1/section58.1-322.03/"
