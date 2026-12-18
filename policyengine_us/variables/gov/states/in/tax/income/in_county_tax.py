from policyengine_us.model_api import *


class in_county_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana county tax"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://iga.in.gov/laws/2024/ic/titles/6#6-3.6",
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3.6-8-7",
        "https://forms.in.gov/Download.aspx?id=16337#page=1",  # Schedule CT-40, line 3 (zero floor)
        "https://forms.in.gov/Download.aspx?id=17279#page=1",  # 2026 Schedule CT-40, lines 3 and 5-7
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        # County calculations are at the person level for each taxpayer in the law
        in_in = tax_unit.household("state_code_str", period) == "IN"
        county = tax_unit.household("county_str", period)
        safe_county = where(in_in & (county != "UNKNOWN"), county, "ADAMS_COUNTY_IN")
        rates = parameters(period).gov.states["in"].tax.income.county_rates
        in_valid_county = in_in & (county != "UNKNOWN")
        rate = np.zeros_like(county, dtype=float)
        rate[in_valid_county] = rates[safe_county[in_valid_county]]
        # IC 6-3.6-2-2(2) and 6-3.6-8-7: Perry County residents exclude income
        # taxed locally in an adjacent Kentucky county (Schedule CT-40, lines 5-6).
        exclusion = tax_unit("in_county_tax_adjacent_state_income_exclusion", period)
        return rate * max_(0, tax_unit("in_agi", period) - exclusion)
