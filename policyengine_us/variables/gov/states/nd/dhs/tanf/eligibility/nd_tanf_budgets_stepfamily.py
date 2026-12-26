from policyengine_us.model_api import *


class nd_tanf_budgets_stepfamily(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Applies the stepfamily rules of North Dakota TANF"
    documentation = (
        "Whether a stepparent without an eligible child of their own, and the "
        "child of both spouses, are left out. Before April 2026 the model neither "
        "counts support received nor deducts the cost of child care. For a family "
        "with one of them it then keeps both people in the grant, because the two "
        "gaps together would take the grant further from the state's amount."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )

    def formula(spm_unit, period, parameters):
        unsettled = spm_unit("nd_tanf_unsettled_child_support", period)
        child_care = spm_unit("nd_tanf_work_child_care_expenses", period)
        return (unsettled <= 0) & (child_care <= 0)

    def formula_2026_04_01(spm_unit, period, parameters):
        return spm_unit.filled_array(True)
