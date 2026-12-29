from policyengine_us.model_api import *


class spm_unit_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit cash assets"
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK

    # Keep cents in entered totals before subtracting excluded members' accounts.
    dtype = np.float64
    adds = ["bank_account_assets", "stock_assets", "bond_assets"]
