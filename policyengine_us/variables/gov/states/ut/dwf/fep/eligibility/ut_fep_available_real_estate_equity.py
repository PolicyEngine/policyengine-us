from policyengine_us.model_api import *


class ut_fep_available_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP available real estate equity on the first day of the month"
    documentation = (
        "Total equity in real property owned by the assistance unit that it can "
        "legally sell or dispose of, including any equity reported as exempt."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=209"

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(0)
