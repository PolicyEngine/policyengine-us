from policyengine_us.model_api import *


class in_lake_county_residential_income_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Indiana Lake County residential income tax credit"
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.1-20-4",
        "https://forms.in.gov/Download.aspx?id=17336#page=31",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = (
            parameters(period)
            .gov.states["in"]
            .tax.income.credits.lake_county_residential
        )
        county = tax_unit.household("county_str", period)
        in_eligible_county = np.isin(county, p.counties)
        # Property taxes paid stand in for owning or buying the homestead.
        pays_property_tax = add(tax_unit, period, ["real_estate_taxes"]) > 0
        filing_status = tax_unit("filing_status", period)
        income = tax_unit("in_lake_county_residential_income_tax_credit_income", period)
        income_eligible = income < p.income_limit[filing_status]
        return in_eligible_county & pays_property_tax & income_eligible
