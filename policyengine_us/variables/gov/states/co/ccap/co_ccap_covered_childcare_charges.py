from policyengine_us.model_api import *


class co_ccap_covered_childcare_charges(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program eligible children's child care charges, without after-school care"
    documentation = (
        "The charges co_ccap_childcare_charges_above_rate comes out of. An "
        "ineligible child's charges aren't among them."
    )
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.132(D) and (E), PDF page 126: the children whose care
        # CCCAP pays.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=126",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        eligible_child = person("co_ccap_child_eligible", period)
        charges = max_(person("co_ccap_childcare_charges", period), 0)
        return spm_unit.sum(charges * eligible_child)
