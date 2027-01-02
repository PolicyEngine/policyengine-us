from policyengine_us.model_api import *


class ne_adc_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC payment standard"
    unit = USD
    definition_period = MONTH
    reference = "https://nebraskalegislature.gov/laws/statutes.php?statute=43-512"
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        return _share_of_need(spm_unit, period, parameters)

    def formula_2015_01_01(spm_unit, period, parameters):
        # Before LB607, form 468-000-322 sets a dollar limit by grant size.
        p = parameters(period).gov.states.ne.dhhs.adc.benefit.payment_maximum
        size = spm_unit("ne_adc_grant_unit_size", period)
        return where(size > 0, p.first_person + p.additional_person * (size - 1), 0)

    def formula_2015_09_01(spm_unit, period, parameters):
        return _share_of_need(spm_unit, period, parameters)


def _share_of_need(spm_unit, period, parameters):
    p = parameters(period).gov.states.ne.dhhs.adc
    need_standard = spm_unit("ne_adc_need_standard", period)
    return need_standard * p.benefit.payment_standard_rate
