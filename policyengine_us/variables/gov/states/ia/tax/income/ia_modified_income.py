from policyengine_us.model_api import *


def _worksheet_income(tax_unit, period, parameters):
    sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
    worksheet_sources = {
        "ia_taxable_income_consolidated": "ia_modified_income_worksheet_taxable_income",
        "taxable_income_deductions": "ia_modified_income_deduction_add_back",
    }
    return add(
        tax_unit,
        period,
        [worksheet_sources.get(source, source) for source in sources],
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
        "https://revenue.iowa.gov/media/4435/download?inline#page=10",
        # PDF pages 3-4: 422.5(7) on lump-sum distributions.
        "https://www.legis.iowa.gov/docs/code/2026/422.5.pdf#page=3",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        return add(tax_unit, period, sources)

    def formula_2023(tax_unit, period, parameters):
        return _worksheet_income(tax_unit, period, parameters)

    def formula_2025(tax_unit, period, parameters):
        income = _worksheet_income(tax_unit, period, parameters)
        # Lump sums count only as far as Iowa taxes them from 2025.
        lump_sum = tax_unit("form_4972_lumpsum_distributions", period)
        # Another home's entry of the exempt amount stores zero here. If every
        # filer qualifies by age or disability, the whole lump sum is exempt.
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        qualifies = person("ia_pension_exclusion_eligible", period)
        entered = tax_unit("ia_exempt_lump_sum_distributions", period)
        exempt = where(tax_unit.any(filer & ~qualifies), entered, lump_sum)
        return income - min_(lump_sum, exempt)
