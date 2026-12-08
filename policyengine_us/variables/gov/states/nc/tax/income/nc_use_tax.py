from policyengine_us.model_api import *


class nc_use_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "North Carolina use tax"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_105/GS_105-269.14.pdf",
        "https://www.ncdor.gov/2025-d-401-individual-income-tax-instructions/open#page=26",
    )
    defined_for = StateCode.NC

    def formula(tax_unit, period, parameters):
        # The 2025 D-401 use tax table (p. 26) uses D-400 line 14.
        taxable_income = tax_unit("nc_taxable_income", period)
        p = parameters(period).gov.states.nc.tax.use_tax
        base_amount = p.base.calc(taxable_income)
        additional_amount = p.additional.calc(taxable_income) * taxable_income
        return base_amount + additional_amount
