from policyengine_us.model_api import *


class va_tanf_child_support_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Virginia TANF child support disregard for eligibility"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"

    def formula_2004_09(spm_unit, period, parameters):
        cap = parameters(period).gov.states.va.dss.tanf.income.deductions.child_support
        received = spm_unit("va_tanf_child_support_received", period)
        counts_in_full = spm_unit(
            "va_tanf_child_support_ineligible_for_disregard", period
        )
        eligible_support = max_(received - max_(counts_in_full, 0), 0)
        return min_(eligible_support, cap)
