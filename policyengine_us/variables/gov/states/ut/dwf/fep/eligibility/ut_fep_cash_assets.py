from policyengine_us.model_api import *


class ut_fep_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP countable cash assets on the first day of the month"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=209"

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_cash_assets", period.this_year)
