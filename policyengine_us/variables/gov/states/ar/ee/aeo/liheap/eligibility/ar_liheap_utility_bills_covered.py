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
        def bill_cents(source):
            return np.rint(spm_unit(source, period).astype(np.float64) * 100)

        # Calculated electricity nets subsidies out of the gross bill. Only
        # an explicit input can add a charge without following subsidy formulas.
        electricity = bill_cents("pre_subsidy_electricity_expense")
        if period in spm_unit.simulation._get_set_input_periods("electricity_expense"):
            electricity = max_(electricity, bill_cents("electricity_expense"))

        # Section 4.8.2 compares the allowance with the full utility bill.
        # Match heating_expense to its underlying bill before adding any excess.
        fuel = spm_unit("heating_type", period)
        types = fuel.possible_values
        electric = (fuel == types.ELECTRICITY) | (fuel == types.SOLAR)
        primary = where(electric, electricity, 0)
        bills = electricity.copy()
        for kind, source in (
            (types.NATURAL_GAS, "gas_expense"),
            (types.PROPANE, "bottled_gas_expense"),
            (types.FUEL_OIL, "fuel_oil_expense"),
            (types.WOOD, "wood_expense"),
            (types.COAL, "coal_expense"),
            (types.OTHER, "other_heating_fuel_expense"),
        ):
            amount = bill_cents(source)
            bills += amount
            matches = fuel == kind
            if kind == types.FUEL_OIL:
                matches = matches | (fuel == types.KEROSENE)
            primary = where(matches, amount, primary)
        heating = bill_cents("heating_expense")
        bills += max_(heating - primary, 0)
        # A reported obligation without a known heating charge leaves the
        # dwelling's total unknown in both seasons. Free primary heat with
        # a billed backup fuel still has a known charge.
        unknown_heat = (
            spm_unit("has_heating_expense", period)
            & (heating == 0)
            & (primary == 0)
            & (bills == electricity)
            & ~spm_unit("ar_liheap_has_secondary_heating_bill", period)
        )
        for source in (
            "cooking_fuel_expense",
            "water_expense",
            "sewage_expense",
            "trash_expense",
        ):
            bills += bill_cents(source)
        # Count each unit once, even when it has several members.
        first_member = spm_unit.members_position == 0
        total = spm_unit.household.sum(spm_unit.project(bills) * first_member)
        unknown = spm_unit.household.any(spm_unit.project(unknown_heat))
        allowance = spm_unit.household("hud_utility_allowance", period)
        cents = np.rint(allowance.astype(np.float64) * 100)
        # A zero schedule amount cannot reimburse a reported obligation.
        return ~unknown & (cents > 0) & (cents >= total)
