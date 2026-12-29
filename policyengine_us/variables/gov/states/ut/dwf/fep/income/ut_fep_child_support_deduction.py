from policyengine_us.model_api import *


class ut_fep_child_support_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support deducted for Utah FEP"
    documentation = (
        "Calculated result, not an input. Deduct child support paid only "
        "when all adults appear to belong to the case."
    )
    unit = USD
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        in_case = spm_unit("ut_fep_all_adults_in_case", period.this_year)
        return where(in_case, add(spm_unit, period, ["child_support_expense"]), 0)
