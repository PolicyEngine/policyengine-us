from policyengine_us.model_api import *


class spm_unit_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit assets"
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK

    # Single precision cannot distinguish the CCDF ceiling from one cent above it.
    dtype = np.float64
