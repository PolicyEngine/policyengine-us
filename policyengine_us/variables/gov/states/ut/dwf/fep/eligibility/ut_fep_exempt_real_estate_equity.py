from policyengine_us.model_api import *


class ut_fep_exempt_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP exempt portion of available real estate equity"
    documentation = (
        "Exempt equity included in the assistance unit's first-day available "
        "equity, including its primary home and qualifying property for sale "
        "during the nine-month exemption under R986-200-232."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=210"

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(0)
