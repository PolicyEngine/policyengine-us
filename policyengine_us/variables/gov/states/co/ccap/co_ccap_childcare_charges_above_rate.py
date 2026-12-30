from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_charges_above_rate import (
    eligible_charges_above_rate,
)


class co_ccap_childcare_charges_above_rate(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program child care charges above the county rate, without after-school care"
    documentation = (
        "The part of co_ccap_charges_above_rate that comes off a bill for "
        "child care alone. The county rate covers a child's child care "
        "charges before after-school care, so a child whose care is all "
        "after school adds nothing."
    )
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.128(T), PDF page 116.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=116",
    )

    def formula(spm_unit, period, parameters):
        charges = spm_unit.members("co_ccap_childcare_charges", period)
        return eligible_charges_above_rate(spm_unit, period, parameters, charges)
