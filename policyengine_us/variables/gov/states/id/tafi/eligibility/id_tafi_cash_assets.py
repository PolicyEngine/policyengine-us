from policyengine_us.model_api import *


class id_tafi_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable cash assets in the eligibility month"
    documentation = (
        "Supply the cash of the assistance unit in the eligibility month "
        "when the annual SPM-unit cash snapshot differs. -1 uses annual cash."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1.0
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=14"
    )
