from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.ccap.copay.nd_ccap_tanf_copay_exception import (
    has_tanf_caretaker_copay_exception,
)
from policyengine_us.variables.gov.states.nd.dhs.ccap.nd_ccap_child_in_payable_care import (
    eligible_non_ssi_child_in_care,
)


class nd_ccap_diversion_waived_care_only(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "North Dakota CCAP Diversion family qualifies for only the waived care of non-SSI children"
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_45_05.htm",
        # PDF pages 2-3
        "https://www.nd.gov/dhs/policymanuals/40028/Content/ML/2026/CCAP%20Release%2026.3%20Effective%20October.1.2026.pdf#page=2",
    )

    def formula_2026_10_01(spm_unit, period, parameters):
        diversion = spm_unit("nd_ccap_diversion_in_period", period)
        return diversion & qualifies_for_partial_waiver(spm_unit, period)


def qualifies_for_partial_waiver(spm_unit, period):
    ordinary_eligible = spm_unit("nd_ccap_ordinary_income_eligible", period)
    exception = spm_unit("nd_ccap_tanf_copay_exception", period)
    caretaker_exception = has_tanf_caretaker_copay_exception(spm_unit, period)
    # If only the SSI exception applies, the income test still applies to
    # the SSI child's care. Waived care for an eligible sibling can be paid.
    has_waived_care = spm_unit.any(
        eligible_non_ssi_child_in_care(spm_unit.members, period)
    )
    return ~ordinary_eligible & exception & ~caretaker_exception & has_waived_care
