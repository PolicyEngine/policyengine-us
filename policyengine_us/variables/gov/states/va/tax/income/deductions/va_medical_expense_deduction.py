from policyengine_us.model_api import *


class va_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia itemized medical expense deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "From 2024, Virginia deducts medical expenses above 10% of conformity "
        "income (Va. Code § 58.1-301(B)(6)). If an entered federal deduction "
        "under 26 USC § 213(a) implies expenses more than $1 above those "
        "entered, Virginia uses the implied expenses."
    )
    reference = "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2025-sch-a-instructions.pdf#page=1"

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
        # Allow a dollar for rounding when Core computes the federal deduction.
        expenses = where(
            implied_expenses > medical_expenses + 1, implied_expenses, medical_expenses
        )
        conformity_agi = max_(tax_unit("va_conformity_agi", period), 0)
        return max_(expenses - virginia_floor * conformity_agi, 0)
