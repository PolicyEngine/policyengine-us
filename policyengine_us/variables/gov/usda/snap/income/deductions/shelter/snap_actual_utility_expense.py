from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    has_complete_utility_inputs,
    total_billed,
)


class snap_actual_utility_expense(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP actual utility expense"
    unit = USD
    documentation = (
        "Utility bills counted in SNAP shelter costs for a household that qualifies "
        "for no utility allowance, in the regions that count them. The model assumes "
        "that the household claims and verifies them. In Kentucky the model needs a year "
        "of qualifying assistance entries and, for a bill for electricity, piped or "
        "bottled gas, fuel oil, wood, coal or another heating fuel, explicit heating "
        "and cooling expense flags. It counts no bill in a home with a member who "
        "can't get SNAP because of immigration status. In Georgia it counts the "
        "electricity bill after the Georgia Power discount."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.9#d_6_iii_G_3",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/14272/document.engrossed.pdf#page=6",
        "https://pamms.dhs.ga.gov/dfcs/snap/3617/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.income.deductions.utility
        region = spm_unit.household("snap_utility_region_str", period)
        allowance_type = spm_unit("snap_utility_allowance_type", period)
        # The household qualifies for neither the standard nor the limited allowance.
        individual = allowance_type == allowance_type.possible_values.IUA
        # Telephone has an allowance of its own. Electricity is before subsidies,
        # which can depend on SNAP.
        bills = total_billed(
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
        # The household pays the electricity bill less this discount. Unlike other
        # subsidies, the discount doesn't depend on SNAP, and it is never more than the
        # bill.
        discount = spm_unit("ga_power_iqd_spm_unit", period)
        complete = has_complete_utility_inputs(spm_unit, period, p)
        return (
            is_in(region, p.actual_expenses)
            * individual
            * complete
            * (bills - discount)
        )
