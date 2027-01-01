from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled._claim_year_report import (
    bill_income,
)


def property_tax_exemption_tier(income, county, thresholds, in_wa):
    # The lookup runs before defined_for masks non-Washington households.
    # Adams County is the model default when a Washington county is unavailable.
    threshold_counties = (
        set(thresholds.tier_1) & set(thresholds.tier_2) & set(thresholds.tier_3)
    )
    has_threshold = np.isin(county, list(threshold_counties))
    county = where(in_wa & has_threshold, county, "ADAMS_COUNTY_WA")
    return select(
        [
            income <= thresholds.tier_1[county],
            income <= thresholds.tier_2[county],
            income <= thresholds.tier_3[county],
        ],
        [1, 2, 3],
        default=0,
    )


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
        income = bill_income(tax_unit, period)
        county = tax_unit.household("county_str", period)
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.income.thresholds
        in_wa = tax_unit.household("state_code_str", period) == "WA"
        return property_tax_exemption_tier(income, county, p, in_wa)
