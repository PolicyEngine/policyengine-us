from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dor.property_tax_exemption.senior_disabled._claim_year_report import (
    claim_year_report,
)


def regular_exempt_assessed_value(assessed_value, tier, benefit, product=np.multiply):
    # RCW 84.36.381(5)(b) sets a floor and percentage for tiers 1 and 2,
    # and an additional valuation cap for tier 2.
    # Use double precision for the percentage calculations.
    assessed_value = np.asarray(assessed_value, dtype=np.float64)
    tier_1_exempt_value = min_(
        max_(
            benefit.tier_1.dollar_floor,
            product(assessed_value, benefit.tier_1.valuation_pct),
        ),
        assessed_value,
    )
    tier_2_exempt_value = min_(
        min_(
            max_(
                benefit.tier_2.dollar_floor,
                product(assessed_value, benefit.tier_2.valuation_pct),
            ),
            benefit.tier_2.valuation_cap,
        ),
        assessed_value,
    )
    return select([tier == 1, tier == 2], [tier_1_exempt_value, tier_2_exempt_value])


class wa_senior_disabled_property_tax_exemption(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Washington Senior Citizens and Disabled Persons Property Tax Exemption"
    definition_period = YEAR
    defined_for = "wa_pte_eligible"
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.wa.dor.property_tax_exemption.senior_disabled.benefit
        annual_taxes = add(tax_unit, period, ["real_estate_taxes"])
        assessed_value = add(tax_unit, period, ["assessed_property_value"])
        tier = tax_unit("wa_pte_tier", period)
        # RCW 84.36.381(5)(a): use the parcel's levies exempt at all tiers.
        # Fall back to the estimated share only when the amount is unknown.
        reported = tax_unit("wa_pte_levies_exempt_for_all_tiers", period)
        full_exempt = where(
            reported >= 0,
            min_(reported, annual_taxes),
            annual_taxes * p.tier_3_exempt_share,
        )
        # The remaining levies are the regular property tax. Convert them to an
        # effective millage using the assessed value of the residence so the
        # valuation-based tier 1 / tier 2 exemptions can be priced.
        regular_taxes = annual_taxes - full_exempt
        regular_rate = where(
            assessed_value > 0,
            regular_taxes / max_(assessed_value, 1),
            0,
        )
        # RCW 84.36.381(6): all tiers exclude growth above the approved
        # valuation. Apply the tier 1 or 2 exemption to what remains.
        approved = claim_year_report(tax_unit, "wa_pte_assessor_approved_value", period)
        valuation = where(
            np.isfinite(approved) & (approved >= 0),
            min_(approved, assessed_value),
            assessed_value,
        )
        exempt_value = regular_exempt_assessed_value(valuation, tier, p)
        relief = (
            full_exempt + (assessed_value - valuation + exempt_value) * regular_rate
        )
        return where((tier == 1) | (tier == 2) | (tier == 3), relief, 0)
