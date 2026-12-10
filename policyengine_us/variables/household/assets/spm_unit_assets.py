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
        # Preserve cents in asset balances around million-dollar limits.
        self.dtype = np.dtype(np.float64)
