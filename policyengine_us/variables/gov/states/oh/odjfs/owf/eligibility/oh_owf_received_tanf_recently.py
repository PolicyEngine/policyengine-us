from policyengine_us.model_api import *


class oh_owf_received_tanf_recently(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Reported TANF receipt within the Ohio Works First reapplication window"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5107.10",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.owf.continuing_eligibility
        received_recently = spm_unit.filled_array(False)
        for months_ago in range(1, p.reapplication_window_months + 1):
            received_recently |= spm_unit("receives_tanf", period.offset(-months_ago))
        return received_recently
