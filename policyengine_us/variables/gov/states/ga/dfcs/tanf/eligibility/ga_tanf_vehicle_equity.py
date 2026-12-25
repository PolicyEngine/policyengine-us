from policyengine_us.model_api import *


class ga_tanf_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vehicle equity available to the Georgia TANF assistance unit"
    documentation = (
        "Sum the nonnegative equity of each owned vehicle, including exempt "
        "vehicles, to the extent it is available to the assistance unit. Exclude "
        "leased vehicles and equity available only to another unit."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1515/"
    defined_for = StateCode.GA

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before subtracting large exempt balances.
        self.dtype = np.float64
