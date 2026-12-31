from policyengine_us.model_api import *


class ky_ktap_payment_maximum(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky K-TAP payment maximum"
    unit = USD
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ky.dcbs.ktap.benefit
        unit_size = spm_unit("ky_ktap_benefit_group_size", period)
        capped_size = np.clip(unit_size, 1, p.max_unit_size)
        return where(unit_size > 0, p.payment_maximum[capped_size], 0)
