from policyengine_us.model_api import *


class ny_drive_clean_rebate(Variable):
    value_type = float
    entity = Household
    label = "New York Drive Clean Rebate"
    unit = USD
    definition_period = YEAR
    reference = "https://www.nyserda.ny.gov/-/media/Project/Nyserda/Files/Programs/Drive-Clean-NY/implementation-manual.pdf#page=8"
    defined_for = StateCode.NY

    def formula_2017(tax_unit, period, parameters):
        schedule = "2017-03-21" if period.start.year == 2017 else period
        p = parameters(schedule).gov.states.ny.nyserda.drive_clean
        purchased_qualifying_vehicle = tax_unit(
            "ny_drive_clean_purchased_qualifying_vehicle", period
        )
        if period.start.year == 2017:
            purchased_before_launch = tax_unit(
                "ny_drive_clean_purchased_before_march_21_2017", period
            )
            purchased_qualifying_vehicle = (
                purchased_qualifying_vehicle & ~purchased_before_launch
            )
        # Calculate vehicle all-electric range
        vehicle_range = tax_unit("ny_drive_clean_vehicle_electric_range", period)
        # Calculate vehicle price
        vehicle_cost = tax_unit("ny_drive_clean_vehicle_cost", period)
        # Calculate rebate size based on range
        rebate_amount_based_on_range = p.amount.calc(vehicle_range)
        # Determine whether or not vehicle is over the MSRP threhold,
        # qualifying for the flat rebate
        vehicle_over_msrp_threshold = vehicle_cost > p.flat_rebate.msrp_threshold
        # If the vehicle is more expensive than the MSRP treshold, the filer
        # receives the flat rebate, otherwise they receive the range-based rebate
        rebate = where(
            vehicle_over_msrp_threshold,
            p.flat_rebate.amount,
            rebate_amount_based_on_range,
        )
        if period.start.year == 2021:
            purchased_after_june_30 = tax_unit(
                "ny_drive_clean_purchased_after_june_30_2021", period
            )
            p_july = parameters("2021-07-01").gov.states.ny.nyserda.drive_clean
            rebate_july = where(
                vehicle_cost > p_july.flat_rebate.msrp_threshold,
                p_july.flat_rebate.amount,
                p_july.amount.calc(vehicle_range),
            )
            rebate = where(purchased_after_june_30, rebate_july, rebate)
        return purchased_qualifying_vehicle * rebate
