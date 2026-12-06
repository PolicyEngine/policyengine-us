from policyengine_us.model_api import *


def federal_standard_or_itemized_deduction(tax_unit, period):
    return where(
        tax_unit("tax_unit_itemizes", period),
        tax_unit("itemized_taxable_income_deductions", period),
        tax_unit("standard_deduction", period),
    )


class ia_modified_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa modified income used in tax-exempt and alternate-tax calculations"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline#page=55",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline#page=55",
        "https://revenue.iowa.gov/media/2754/download?inline",
        "https://revenue.iowa.gov/media/4098/download?inline",
        # PDF pages 9-10
        "https://revenue.iowa.gov/media/4435/download?inline#page=9",
        # PDF pages 3-4
        "https://www.legis.iowa.gov/docs/code/2026/422.5.pdf#page=3",
    )
    defined_for = "ia_return_income_required"

    def formula(tax_unit, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        return add(tax_unit, period, sources)

    def formula_2023(tax_unit, period, parameters):
        deduction = federal_standard_or_itemized_deduction(tax_unit, period)
        agi = tax_unit("adjusted_gross_income", period)
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        return add(tax_unit, period, sources) + min_(deduction, max_(0, agi))

    def formula_2024(tax_unit, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        deduction = federal_standard_or_itemized_deduction(tax_unit, period)
        return add(tax_unit, period, sources) + deduction

    def formula_2025(tax_unit, period, parameters):
        income = ia_modified_income.formula_2024(tax_unit, period, parameters)
        senior_deduction = tax_unit("additional_senior_deduction", period)
        lump_sum = tax_unit("form_4972_lumpsum_distributions", period)
        exempt_lump_sum = tax_unit("ia_exempt_lump_sum_distributions", period)
        return income + senior_deduction - min_(lump_sum, exempt_lump_sum)
