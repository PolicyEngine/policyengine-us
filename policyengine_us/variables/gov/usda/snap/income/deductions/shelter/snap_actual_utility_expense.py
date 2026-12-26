from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    energy_assistance_is_open,
)


class snap_actual_utility_expense(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP actual utility expense"
    unit = USD
    documentation = (
        "Utility bills counted in SNAP shelter costs for a household that qualifies "
        "for no utility allowance, in the regions that count them. The model assumes "
        "that the household claims and verifies them. Where energy assistance could "
        "give the household the standard allowance, the bills count only up to that "
        "allowance until has_snap_qualifying_energy_assistance says whether it does."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.9#d_6_iii_G_3",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/14272/document.engrossed.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.income.deductions.utility
        region = spm_unit.household("snap_utility_region_str", period)
        allowance_type = spm_unit("snap_utility_allowance_type", period)
        # The household qualifies for neither the standard nor the limited allowance.
        individual = allowance_type == allowance_type.possible_values.IUA
        # Telephone has an allowance of its own. Electricity is before subsidies,
        # which can depend on SNAP.
        bills = add(
            spm_unit,
            period,
            [
                "pre_subsidy_electricity_expense",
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
            ],
        )
        # With energy assistance, the household would get the standard allowance and no
        # more. So while it is open whether it has any, higher bills don't count in full.
        is_open = energy_assistance_is_open(spm_unit, period, p)
        counted_bills = where(is_open, min_(bills, p.standard.main[region]), bills)
        return is_in(region, p.actual_expenses) * individual * counted_bills
