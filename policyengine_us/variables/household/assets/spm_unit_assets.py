from policyengine_us.model_api import *


class spm_unit_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit assets"
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Single precision cannot distinguish the CCDF ceiling from one cent above it.
        self.dtype = np.float64
