from policyengine_us.model_api import *


class ca_oc_general_relief_countable_vehicle_value(Variable):
    value_type = float
    entity = SPMUnit
    label = "Orange County General Relief countable vehicle value"
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    defined_for = "in_oc"
    reference = "https://www.ssa.ocgov.com/sites/ssa/files/2023-04/GR%20Reg%20SECTION%2060%20-%20Approved%20-%20March%202023_0.pdf#page=2"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.oc.general_relief.resources
        household = spm_unit.household
        gross = round_to_cents(household("household_vehicles_value", period))
        debt = round_to_cents(household("household_vehicles_debt", period))
        reported_equity = household("household_vehicles_equity", period)
        equity = max_(
            0,
            where(reported_equity != 0, round_to_cents(reported_equity), gross - debt),
        )
        exempt_equity = round_to_cents(
            spm_unit("ca_oc_general_relief_exempt_vehicle_equity", period)
        )
        # With only an aggregate, infer the net value of a single vehicle.
        # An aggregate for multiple vehicles cannot establish an exemption.
        vehicle_count = household("household_vehicles_owned", period)
        exempt_equity = where(
            exempt_equity >= 0, exempt_equity, where(vehicle_count <= 1, equity, 0)
        )
        exemption = where(
            exempt_equity <= p.vehicle_exclusion, min_(exempt_equity, equity), 0
        )
        return round_to_cents(equity - exemption)
