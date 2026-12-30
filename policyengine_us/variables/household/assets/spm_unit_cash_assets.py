from policyengine_us.model_api import *
from policyengine_us.tools.cash_assets import CASH_ACCOUNTS, cash_account_totals


class spm_unit_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "SPM unit cash assets"
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK

    # Keep cents in entered totals before subtracting excluded members' accounts.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        _, total = cash_account_totals(spm_unit, period, CASH_ACCOUNTS)
        return total
