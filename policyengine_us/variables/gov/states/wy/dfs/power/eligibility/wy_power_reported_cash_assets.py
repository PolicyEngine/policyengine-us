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
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"  # §801(F)
    documentation = (
        "Enter the nonnegative balance of the assistance unit's countable cash "
        "assets on the first day of the month. An omitted report uses the annual "
        "SPM unit cash asset balance for that month."
    )
