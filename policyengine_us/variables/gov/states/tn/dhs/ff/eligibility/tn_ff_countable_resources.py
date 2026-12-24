from policyengine_us.model_api import *


class tn_ff_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=2",
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=6",
    )
    defined_for = StateCode.TN

    def formula_2008_11_01(spm_unit, period, parameters):
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        vehicle_equity = spm_unit.household("household_vehicles_equity", year)

        # Treat the vehicle as debt-free when only its market value is reported.
        simulation = spm_unit.simulation
        equity_holder = simulation.get_holder("household_vehicles_equity")
        equity_reported = any(
            input_period.start <= year.start
            for input_period in equity_holder.get_input_periods(simulation.branch_name)
        )
        vehicle_value = spm_unit.household("household_vehicles_value", year)
        vehicle_equity = where(equity_reported, vehicle_equity, vehicle_value)

        p = parameters(period).gov.states.tn.dhs.ff.resources
        countable_vehicle_equity = max_(vehicle_equity - p.vehicle_exemption, 0)
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        return cash_assets + countable_vehicle_equity + max_(real_estate_equity, 0)
