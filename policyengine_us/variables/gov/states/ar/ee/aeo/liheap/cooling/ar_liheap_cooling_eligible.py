from policyengine_us.model_api import *


class ar_liheap_cooling_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Eligible for Arkansas LIHEAP summer regular cooling assistance"
    defined_for = StateCode.AR
    reference = (
        # FY2026 state plan sections 3.1-3.3: the heating income chart and an
        # energy burden; no asset test.
        # PDF pages 12-13
        "https://liheapch.acf.gov/docs/2026/state-plans/AR_Plan_2026.pdf#page=12",
        # FY2027 state plan sections 3.1-3.3, the same rules.
        # PDF pages 12-13
        "https://liheapch.acf.gov/docs/2027/state-plans/AR_Plan_2027.pdf#page=12",
        # FFY 2026 manual section 2.1: "Only electric benefits are available
        # during the Summer Program." Sections 4.8-4.8.3 and figures 7-9: the
        # energy burden of a household that receives a utility bill, lives in
        # subsidized housing or has utilities included in the rent.
        # PDF pages 20, 54-56
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=54",
        # FFY 2025 manual sections 2.1 and 4.8-4.8.3, the same rules.
        # PDF pages 29, 63-64
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("ar_liheap_household_size", period)
        income = spm_unit("ar_liheap_countable_income", period)
        income_limit = spm_unit("ar_liheap_income_limit", period)
        # Plan item 3.3 (page 13) and manual section 4.8.1 (page 54) find an
        # energy burden in a utility bill the household receives, and summer
        # pays electric benefits only. No separate cooling cost is required.
        electricity = spm_unit("pre_subsidy_electricity_expense", period)
        # Plan item 3.3 also makes unsubsidized renters with utilities included
        # in the rent eligible.
        subsidized = spm_unit.household("is_in_public_housing", period) | spm_unit(
            "receives_housing_assistance", period
        )
        utilities_in_rent = ~spm_unit.household("tenant_pays_utilities", period) & (
            add(spm_unit, period, ["rent"]) > 0
        )
        # Section 4.8.2 (page 55) tests the full bill covered by the subsidy.
        # Count tenant-paid utilities in cents, excluding telephone service
        # and avoiding a second count of the primary heating bill.
        bills = np.rint(electricity.astype(np.float64) * 100)
        for source in (
            "gas_expense",
            "bottled_gas_expense",
            "fuel_oil_expense",
            "wood_expense",
            "coal_expense",
            "other_heating_fuel_expense",
            "cooking_fuel_expense",
            "water_expense",
            "sewage_expense",
            "trash_expense",
        ):
            bills += np.rint(spm_unit(source, period).astype(np.float64) * 100)
        allowance = spm_unit.household("hud_utility_allowance", period)
        uncovered = bills > np.rint(allowance.astype(np.float64) * 100)
        restricted = spm_unit("ar_liheap_subsidy_cannot_apply_to_electric_bill", period)
        direct = (electricity > 0) & (~subsidized | uncovered | restricted)
        responsible = direct | (utilities_in_rent & ~subsidized)
        return (size > 0) & (income <= income_limit) & responsible
