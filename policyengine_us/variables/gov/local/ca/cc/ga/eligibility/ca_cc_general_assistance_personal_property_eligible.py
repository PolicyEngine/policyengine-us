from policyengine_us.model_api import *


class ca_cc_general_assistance_personal_property_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Meets property limit for Contra Costa County General Assistance"
    defined_for = "in_cc"
    reference = (
        "https://ehsd.org/aging-and-adult-services/general-assistance/",
        # Other resource exclusions (home, jewelry, property-tax escrow,
        # cash < $50) are listed in the GA-80 brochure but are not modeled
        # separately; we treat `personal_property` as the net countable
        # non-cash asset figure.
        "https://ehsd.org/wp-content/uploads/2025/05/GA-Brochure_ENGLISH_Apr2025_FA_Digital.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.cc.general_assistance.personal_property
        # The brochure exempts only money held for property taxes and amounts
        # under $50, so cash counts toward the limit; spm_unit_cash_assets
        # aggregates it, and personal_property covers non-cash items.
        cash_and_property = add(
            spm_unit, period.this_year, ["spm_unit_cash_assets", "personal_property"]
        )
        vehicle_value = spm_unit(
            "ca_cc_general_assistance_countable_vehicle_value", period.this_year
        )
        countable_property = cash_and_property + vehicle_value
        # Keep fractions of a cent from the average vehicle value.
        return (
            where(
                has_whole_cents(vehicle_value),
                round_to_cents(countable_property),
                countable_property,
            )
            <= p.limit
        )
