from policyengine_us.model_api import *


def ar_investment_interest_adjustment(tax_unit, period, misc_deduction):
    """Replace federal Form 4952 line 8 with Arkansas AR3 line 11."""
    # Ark. Code § 26-51-415 adopts § 163 as of January 1, 2017.
    # AR3 instructions (2025, PDF pp. 21–22) allow investment fees under
    # Arkansas's miscellaneous deduction. Use that allowance on line 5.
    interest = tax_unit("form_4952_total_investment_interest_expense", period)
    income = tax_unit("form_4952_investment_income", period)
    fees = min_(
        tax_unit_non_dep_add(tax_unit, period, ["investment_fees"]),
        tax_unit_non_dep_add(
            tax_unit, period, ["other_limited_miscellaneous_deductions"]
        ),
    )
    allowed_fees = max_(0, min_(fees, tax_unit(misc_deduction, period)))
    other_expenses = max_(
        0,
        tax_unit_non_dep_add(tax_unit, period, ["investment_expenses"]),
    )
    allowed_interest = min_(interest, max_(0, income - allowed_fees - other_expenses))
    return allowed_interest - tax_unit("investment_interest_expense_deduction", period)
