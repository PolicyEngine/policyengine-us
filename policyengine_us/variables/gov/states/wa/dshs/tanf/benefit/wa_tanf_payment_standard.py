from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_payment_standard,
)


class wa_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020"
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        size = spm_unit("wa_tanf_assistance_unit_size", period)
        return get_wa_payment_standard(size, period, parameters)
