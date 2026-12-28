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
        reported_equity = round_to_cents(household("household_vehicles_equity", period))
        # Section 60.4.c tests the net value. Use the equity where somebody
        # entered it, and the value less the debt otherwise.
        equity = where(reported_equity > 0, reported_equity, max_(gross - debt, 0))
        exempt_equity = round_to_cents(
            spm_unit("ca_oc_general_relief_exempt_vehicle_equity", period)
        )
        # One vehicle worth no more than the limit is excluded, and one worth
        # more counts in full. Use the aggregate as a proxy for one vehicle
        # when individual vehicle values are unavailable.
        exempt_equity = where(exempt_equity >= 0, exempt_equity, equity)
        exemption = where(
            exempt_equity <= p.vehicle_exclusion, min_(exempt_equity, equity), 0
        )
        return round_to_cents(equity - exemption)
