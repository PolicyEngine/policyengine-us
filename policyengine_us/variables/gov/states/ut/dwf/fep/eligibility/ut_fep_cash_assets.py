from policyengine_us.model_api import *


class ut_fep_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP countable cash assets on the first day of the month"
    unit = USD
    quantity_type = STOCK
    default_value = -1
    documentation = (
        "Enter cash on the first day of the month, including zero. "
        "At -1 (not entered), the year's cash assets count. Use the same "
        "months for all families because monthly entries can displace another "
        "family's annual entry from that month on."
    )
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=209"

    def formula(spm_unit, period, parameters):
        return -1
