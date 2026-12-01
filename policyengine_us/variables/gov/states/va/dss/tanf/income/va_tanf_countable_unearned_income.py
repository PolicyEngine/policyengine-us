from policyengine_us.model_api import *


class va_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=61"

    def formula_2004_09(spm_unit, period, parameters):
        cap = parameters(period).gov.states.va.dss.tanf.income.deductions.child_support
        unearned = spm_unit("va_tanf_unearned_income_before_deductions", period)
        disregard = spm_unit("va_tanf_child_support_disregard", period)
        expected_by_dcse = spm_unit("va_tanf_child_support_expected_by_dcse", period)
        # Leave room for the expected DCSE disregard in the initial payment month.
        payment_disregard = min_(disregard, max_(cap - max_(expected_by_dcse, 0), 0))
        return max_(unearned - payment_disregard, 0)
