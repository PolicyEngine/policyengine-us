from policyengine_us.model_api import *


class oh_owf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF dependent care deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    # Ohio Administrative Code 5101:1-23-20(H)(1)(b) and (H)(2)(c).
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"

    def formula_2022_07_07(spm_unit, period, parameters):
        child_care = spm_unit("childcare_expenses", period)
        adult_care = add(spm_unit, period, ["care_expenses"])
        return child_care + max_(adult_care, 0)
