from policyengine_us.model_api import *


class va_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized medical expense deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Only Virginia returns receive this deduction. From 2024, Virginia "
        "Schedule A deducts expenses above 10% of conformity income under "
        "Va. Code § 58.1-301(B)(6). A positive federal deduction plus 7.5% "
        "of nonnegative AGI implies expenses under 26 USC § 213(a). Use "
        "that estimate if no positive expenses are listed or it exceeds "
        "listed expenses by more than $1. At zero income this restores a "
        "$1 deduction. A Maryland return with $100,000 of wages, $2,000 of "
        "expenses and an $8,000 federal deduction no longer shows $5,500 "
        "in Virginia deductions. Neither example changes tax paid. Correct "
        "missing income or a stale federal deduction in the inputs."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-301/",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2024-schedule-a-instructions.pdf#page=1",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-sch-a-instructions.pdf#page=1",
        "https://uscode.house.gov/us/usc/t26/s213/",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        return tax_unit("medical_expense_deduction", period)

    def formula_2024(tax_unit, period, parameters):
        p = parameters(period).gov
        virginia_floor = (
            p.states.va.tax.income.deductions.itemized.medical_expense_floor
        )
        medical_expenses = tax_unit("itemized_medical_expenses", period)
        federal_agi = max_(tax_unit("adjusted_gross_income", period), 0).astype(
            "float64"
        )
        federal_deduction = tax_unit("medical_expense_deduction", period).astype(
            "float64"
        )
        federal_floor = p.irs.deductions.itemized.medical.floor * federal_agi

        # A positive federal deduction implies expenses above the federal floor.
        implied_expenses = where(
            federal_deduction > 0, federal_deduction + federal_floor, 0
        )
        # Allow for rounding only when there are expenses to compare.
        use_implied = (medical_expenses <= 0) | (
            implied_expenses > medical_expenses + 1
        )
        expenses = where(use_implied, implied_expenses, medical_expenses)
        conformity_agi = max_(tax_unit("va_conformity_agi", period), 0)
        return max_(expenses - virginia_floor * conformity_agi, 0)
