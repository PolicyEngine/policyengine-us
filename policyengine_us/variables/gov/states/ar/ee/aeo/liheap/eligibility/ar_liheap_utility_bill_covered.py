from policyengine_us.model_api import *


class ar_liheap_utility_bill_covered(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Arkansas LIHEAP utility allowance covers the full energy bill"
    defined_for = StateCode.AR
    reference = "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=55"

    def formula(spm_unit, period, parameters):
        allowance = spm_unit("ar_liheap_applicable_utility_allowance", period)
        subsidized = spm_unit.household("is_in_public_housing", period) | spm_unit(
            "receives_housing_assistance", period
        )
        # Section 4.8.2 compares one allowance with the whole bill. Count
        # electricity once even when it supplies both heating and cooling.
        electricity = spm_unit("pre_subsidy_electricity_expense", period)
        fuel = spm_unit("heating_type", period)
        types = fuel.possible_values
        electric_heat = (fuel == types.ELECTRICITY) | (fuel == types.SOLAR)
        heating = spm_unit("heating_expense", period)
        # Include secondary fuel bills. A directly supplied heating expense
        # may stand in for a missing primary bill, so keep it as a floor.
        other_fuels = add(
            spm_unit,
            period,
            [
                "gas_expense",
                "bottled_gas_expense",
                "fuel_oil_expense",
                "wood_expense",
                "coal_expense",
                "other_heating_fuel_expense",
            ],
        )
        bills = where(
            electric_heat,
            max_(heating, electricity) + other_fuels,
            electricity + max_(heating, other_fuels),
        )
        return subsidized & (bills > 0) & (allowance >= bills)
