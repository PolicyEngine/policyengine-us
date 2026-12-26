from policyengine_us.model_api import *


class ar_liheap_utility_bills_covered(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.AR
    label = "Arkansas LIHEAP utility allowance covers the household's bills"
    reference = (
        # FFY 2026 and 2025 manuals, section 4.8.2.
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=55",
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=63",
    )

    def formula(spm_unit, period, parameters):
        electricity = spm_unit("pre_subsidy_electricity_expense", period)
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
        # Count each unit once, even when it has several members.
        first_member = spm_unit.members_position == 0
        total = spm_unit.household.sum(spm_unit.project(bills) * first_member)
        allowance = spm_unit.household("hud_utility_allowance", period)
        cents = np.rint(allowance.astype(np.float64) * 100)
        # A zero schedule amount cannot reimburse a reported obligation.
        return (cents > 0) & (cents >= total)
