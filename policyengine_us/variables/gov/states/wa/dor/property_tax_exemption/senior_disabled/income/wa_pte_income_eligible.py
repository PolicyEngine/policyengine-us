from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled._claim_year_report import (
    bill_income,
)


class wa_pte_income_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Income-eligible for the Washington Senior Citizens and Disabled Persons Property Tax Exemption"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        income = bill_income(tax_unit, period)
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.income.thresholds
        # The lookup runs before defined_for masks non-Washington households.
        # Use Adams County, the model's default for a Washington household
        # without a county, whenever the county key cannot be used.
        county = tax_unit.household("county_str", period)
        in_wa = tax_unit.household("state_code_str", period) == "WA"
        has_threshold = np.isin(county, list(p.tier_3))
        county = where(in_wa & has_threshold, county, "ADAMS_COUNTY_WA")
        # Tier 3 is the highest qualifying income threshold; income above it
        # disqualifies the household from any tier of the exemption.
        return income <= p.tier_3[county]
