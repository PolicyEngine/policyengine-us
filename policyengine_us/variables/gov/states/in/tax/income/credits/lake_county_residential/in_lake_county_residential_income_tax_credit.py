from policyengine_us.model_api import *


class in_lake_county_residential_income_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana Lake County residential income tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-20-5",
        "https://forms.in.gov/Download.aspx?id=17336#page=31",
    )
    defined_for = "in_lake_county_residential_income_tax_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = (
            parameters(period)
            .gov.states["in"]
            .tax.income.credits.lake_county_residential
        )
        filing_status = tax_unit("filing_status", period)
        income = tax_unit("in_lake_county_residential_income_tax_credit_income", period)
        phase_out_amount = p.phase_out.rate * (p.income_limit[filing_status] - income)
        cap = where(
            income < p.phase_out.start[filing_status],
            p.amount[filing_status],
            phase_out_amount,
        )
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        return min_(property_tax, max_(cap, 0))
