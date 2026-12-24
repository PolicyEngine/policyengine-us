from policyengine_us.model_api import *


class mn_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota medical expense deduction"
    unit = USD
    documentation = (
        "Medical and dental expenses deductible as a Minnesota itemized "
        "deduction: the federal section 213 amount, except with Minnesota's "
        "own percentage of adjusted gross income as the floor."
    )
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0122#stat.290.0122.6",
        # 2026 Schedule M1SA, lines 1-4
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1sa-26.pdf#page=1",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        expense = tax_unit("itemized_medical_expenses", period)
        p = parameters(period).gov.states.mn.tax.income.deductions.itemized.medical
        floor = p.floor * tax_unit("positive_agi", period)
        return max_(0, expense - floor)
