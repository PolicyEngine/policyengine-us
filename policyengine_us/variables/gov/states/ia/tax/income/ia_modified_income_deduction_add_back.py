from policyengine_us.model_api import *


class ia_modified_income_deduction_add_back(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal deductions added back to Iowa modified income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.5.pdf#page=1",
        "https://revenue.iowa.gov/media/2754/download?inline#page=1",
        "https://revenue.iowa.gov/media/4152/download?inline#page=10",
        "https://revenue.iowa.gov/media/4435/download?inline#page=10",
    )
    defined_for = StateCode.IA

    def formula_2023(tax_unit, period, parameters):
        deductions = tax_unit("taxable_income_deductions", period)
        agi = tax_unit("adjusted_gross_income", period)
        standard_or_itemized = where(
            tax_unit("tax_unit_itemizes", period),
            tax_unit("itemized_taxable_income_deductions", period),
            tax_unit("standard_deduction", period),
        )
        return deductions - max_(0, standard_or_itemized - max_(0, agi))

    def formula_2024(tax_unit, period, parameters):
        # Iowa line 2 includes the full standard or itemized deduction.
        return tax_unit("taxable_income_deductions", period)

    def formula_2025(tax_unit, period, parameters):
        deductions = tax_unit("taxable_income_deductions", period)
        # Iowa adds back the Schedule 1-A senior deduction as a personal exemption.
        # The three other Schedule 1-A deductions stay in taxable income.
        deductions_kept = add(
            tax_unit,
            period,
            [
                "tip_income_deduction",
                "overtime_income_deduction",
                "auto_loan_interest_deduction",
            ],
        )
        return deductions - deductions_kept
