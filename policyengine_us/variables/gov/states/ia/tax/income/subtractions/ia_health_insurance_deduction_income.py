from policyengine_us.model_api import *


class ia_health_insurance_deduction_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa income for the health insurance deduction limit"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Iowa taxable income before the health insurance deduction, plus the "
        "add-backs of the Health Insurance Taxable Income Worksheet: the "
        "federal standard or itemized deduction up to federal adjusted gross "
        "income, the personal exemption, the qualified business income "
        "deduction, and retirement income Iowa does not tax."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=6",
        "https://revenue.iowa.gov/media/2811/download?inline#page=71",
        "https://revenue.iowa.gov/media/4152/download?inline#page=69",
        "https://revenue.iowa.gov/media/4435/download?inline#page=73",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ia.tax.income
        # Worksheet line 1, computed without the deduction itself (line 2f).
        # Iowa taxable income on IA 1040 line 4 can be negative here, since
        # IA 1040 line 3 may be negative.
        other_subtractions = [
            variable
            for variable in p.taxable_income.subtractions
            if variable != "ia_health_insurance_deduction"
        ]
        subtractions = max_(
            0, tax_unit_non_dep_add(tax_unit, period, other_subtractions)
        )
        additions = tax_unit("ia_additions_consolidated", period)
        federal_taxable_income = tax_unit("taxable_income", period)
        taxable_income = federal_taxable_income + additions - subtractions
        # Line 2a: the federal standard or itemized deduction, to the extent
        # it does not exceed federal adjusted gross income.
        itemizes = tax_unit("tax_unit_itemizes", period)
        deduction = where(
            itemizes,
            tax_unit("itemized_taxable_income_deductions", period),
            tax_unit("standard_deduction", period),
        )
        agi = tax_unit("adjusted_gross_income", period)
        capped_deduction = min_(deduction, max_(0, agi))
        # Lines 2b-2e.
        add_backs = tax_unit_non_dep_add(
            tax_unit, period, p.subtractions.health_insurance.income_add_backs
        )
        return taxable_income + capped_deduction + add_backs
