from policyengine_us.model_api import *


class wa_pte_tier(Variable):
    value_type = int
    entity = TaxUnit
    label = "Washington Senior/Disabled Property Tax Exemption tier"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        income = tax_unit("wa_pte_combined_disposable_income", period)
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.income.thresholds
        # The lookup runs before defined_for masks non-Washington households.
        # Use Adams County, the model's default for a Washington household
        # without a county, whenever the county key cannot be used.
        county = tax_unit.household("county_str", period)
        in_wa = tax_unit.household("state_code_str", period) == "WA"
        threshold_counties = set(p.tier_1) & set(p.tier_2) & set(p.tier_3)
        has_threshold = np.isin(county, list(threshold_counties))
        county = where(in_wa & has_threshold, county, "ADAMS_COUNTY_WA")
        return select(
            [
                income <= p.tier_1[county],
                income <= p.tier_2[county],
                income <= p.tier_3[county],
            ],
            [1, 2, 3],
            default=0,
        )
