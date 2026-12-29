from policyengine_us.model_api import *


class ia_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa itemized medical expense deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # 2018 IA Schedule A, lines 1 to 3.
        "https://revenue.iowa.gov/media/2298/download?inline=#page=1",
        # 2018 IA 1040 expanded instructions, Schedule A line 2, PDF pages 50-51.
        "https://revenue.iowa.gov/media/2228/download?inline=#page=50",
        # 2019 IA Schedule A, lines 1 to 3.
        "https://revenue.iowa.gov/media/2490/download?inline=#page=1",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov
        iowa_floor = p.states.ia.tax.income.deductions.itemized.medical_expense_floor
        federal_floor = p.irs.deductions.itemized.medical.floor
        expenses = tax_unit("itemized_medical_expenses", period)
        federal_agi = tax_unit("positive_agi", period)
        # Apply the change to the federal deduction, so a supplied federal
        # deduction without its expenses carries through unchanged.
        above_iowa_floor = max_(expenses - iowa_floor * federal_agi, 0)
        above_federal_floor = max_(expenses - federal_floor * federal_agi, 0)
        federal_deduction = tax_unit("medical_expense_deduction", period)
        return max_(federal_deduction + above_iowa_floor - above_federal_floor, 0)
