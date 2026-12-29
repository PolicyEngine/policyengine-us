from policyengine_us.model_api import *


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
        "https://revenue.iowa.gov/media/4435/download?inline#page=10",
        # PDF pages 3-4: 422.5(7) on lump-sum distributions.
        "https://www.legis.iowa.gov/docs/code/2026/422.5.pdf#page=3",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        return add(tax_unit, period, sources)

    def formula_2025(tax_unit, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        income = add(tax_unit, period, sources)
        # Lump sums count only as far as Iowa taxes them from 2025.
        lump_sum = tax_unit("form_4972_lumpsum_distributions", period)
        exempt = tax_unit("ia_exempt_lump_sum_distributions", period)
        return income - min_(lump_sum, exempt)
