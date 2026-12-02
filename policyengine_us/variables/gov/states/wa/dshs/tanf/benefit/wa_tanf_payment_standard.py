from policyengine_us.model_api import *


def payment_standard_for_size(tanf_parameters, size):
    size_capped = min_(max_(size, 1), tanf_parameters.maximum_family_size).astype(int)
    return where(size > 0, tanf_parameters.payment_standard.amount[size_capped], 0)


class wa_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-478-0020"
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wa.dshs.tanf
        size = spm_unit("spm_unit_size", period)
        return payment_standard_for_size(p, size)
