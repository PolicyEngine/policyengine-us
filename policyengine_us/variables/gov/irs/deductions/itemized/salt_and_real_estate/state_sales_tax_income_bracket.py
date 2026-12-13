from policyengine_us.model_api import *


class state_sales_tax_income_bracket(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "State Sales Tax Income Bracket"
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=5"

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.state_sales_tax_table
        # Page 5 of the 2025 Schedule A instructions starts from "your" AGI, the
        # filer's and a joint filer's spouse's. Dependents count in family size.
        income = tax_unit_non_dep_add(tax_unit, period, p.income_sources)
        return p.income_bracket.calc(income)
