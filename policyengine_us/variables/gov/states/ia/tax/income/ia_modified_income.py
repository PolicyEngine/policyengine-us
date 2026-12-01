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
    )
    defined_for = "ia_income_tax_base_applies"

    def formula(tax_unit, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.modified_income.sources
        return add(tax_unit, period, sources)

    def formula_2023(tax_unit, period, parameters):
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
