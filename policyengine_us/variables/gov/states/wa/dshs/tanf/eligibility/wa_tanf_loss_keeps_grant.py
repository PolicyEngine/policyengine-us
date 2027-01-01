from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    loss_keeps_grant,
)


class wa_tanf_loss_keeps_grant(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington family with a business loss keeps the grant for everybody"
    documentation = (
        "Whether a business loss lowers somebody's other earnings in a home where "
        "anybody gets SSI, or where somebody other than the head and the head's "
        "spouse has income. The grant is then the standard for everybody, less "
        "everybody's income after the loss. TANF, SFA and RCA all ask for this, "
        "many times a month."
    )
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0085",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
    )

    def formula(spm_unit, period, parameters):
        return loss_keeps_grant(spm_unit, period, parameters)
