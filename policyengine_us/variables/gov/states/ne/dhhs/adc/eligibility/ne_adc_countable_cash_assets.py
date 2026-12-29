from policyengine_us.model_api import *


class ne_adc_countable_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Cash assets counted for Nebraska ADC"
    documentation = (
        "Cash assets available in the month, including resources deemed "
        "from an ineligible parent. Defaults to the annual SPM unit cash balance."
    )
    definition_period = MONTH
    unit = USD
    quantity_type = STOCK

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_cash_assets", period.this_year)
