from policyengine_us.model_api import *


class wy_power_reported_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER cash assets reported as of the first of the month"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.WY
    default_value = -1
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"  # §§801(F), 806
    documentation = (
        "Enter the nonnegative first-of-month balance of all countable cash "
        "assets replacing spm_unit_cash_assets (bank balances, stocks, and "
        "bonds), net of outstanding checks and excluding income counted in "
        "that month under Wyoming DFS §§801(F) and 806. An omitted report "
        "uses the annual SPM unit cash asset balance for that month."
    )
