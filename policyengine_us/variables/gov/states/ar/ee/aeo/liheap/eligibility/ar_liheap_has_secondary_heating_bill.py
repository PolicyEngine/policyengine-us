from policyengine_us.model_api import *


class ar_liheap_has_secondary_heating_bill(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.AR
    label = (
        "Arkansas LIHEAP household has a bill for its requested secondary heating fuel"
    )
    reference = (
        # FFY 2026 manual sections 4.8.1 and 6.1 and Appendix B.
        # PDF pages 54, 73, 145-146
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=54",
        # PDF pages 63, 78
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=63",
    )

    def formula(spm_unit, period, parameters):
        # NONE, UNSPECIFIED and SOLAR have no separately billed matrix.
        paid = False
        secondary = spm_unit("ar_liheap_requested_secondary_heating_type", period)
        fuels = secondary.possible_values
        for kind, bill in (
            (fuels.ELECTRICITY, "pre_subsidy_electricity_expense"),
            (fuels.NATURAL_GAS, "gas_expense"),
            (fuels.PROPANE, "bottled_gas_expense"),
            (fuels.FUEL_OIL, "fuel_oil_expense"),
            (fuels.KEROSENE, "fuel_oil_expense"),
            (fuels.WOOD, "wood_expense"),
            (fuels.COAL, "coal_expense"),
            (fuels.OTHER, "other_heating_fuel_expense"),
        ):
            paid = paid | ((secondary == kind) & (spm_unit(bill, period) > 0))
        # A default false checks only primary heat. An explicit denial
        # rules out separate heating costs for both eligibility and payment.
        if period in spm_unit.simulation._get_set_input_periods("has_heating_expense"):
            paid = paid & spm_unit("has_heating_expense", period)
        return paid
