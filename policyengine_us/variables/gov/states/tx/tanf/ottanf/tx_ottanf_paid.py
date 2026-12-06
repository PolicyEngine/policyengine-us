from policyengine_us.model_api import *


class tx_ottanf_paid(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas One-Time TANF grant if the selected benefit is claimed"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf#C112"
    )

    def formula(spm_unit, period, parameters):
        grant_month = spm_unit("tx_ottanf_grant_month", period.this_year)
        selected = grant_month == period.start.month
        if not selected.any():
            return spm_unit.filled_array(0.0)
        return where(selected, spm_unit("tx_ottanf", period), 0)
