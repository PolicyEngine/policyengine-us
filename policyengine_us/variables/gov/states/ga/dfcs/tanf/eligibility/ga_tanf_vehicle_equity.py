from policyengine_us.model_api import *


class ga_tanf_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vehicle equity available to the Georgia TANF assistance unit"
    documentation = (
        "Without monthly data, estimate from annual household equity only if "
        "one SPM unit covers the household. Supply the actual monthly amount "
        "when ownership, acquisition dates or available shares are known. "
        "Sum the nonnegative equity of each owned vehicle, including exempt "
        "vehicles, to the extent it is available to the assistance unit. Exclude "
        "leased vehicles and equity available only to another unit. Apply section "
        "1505 joint ownership and deeming rules. Report acquisition-month "
        "equity for continuing recipients and disability adaptations in "
        "ga_tanf_disregarded_vehicle_equity if included here."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1505/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1515/",
    )
    defined_for = StateCode.GA

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before subtracting large exempt balances.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        # Only attribute a household stock when the unit covers the household.
        year = period.this_year
        sole_unit = spm_unit("spm_unit_size", year) == spm_unit.household(
            "household_size", year
        )
        equity = spm_unit.household("household_vehicles_equity", year)
        return where(sole_unit, max_(equity, 0), 0)
