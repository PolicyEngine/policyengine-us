from policyengine_us.model_api import *


class de_tanf_net_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF net earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=13",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=7",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        # The applicant test deducts work expenses and dependent care.
        gross_earned = add(spm_unit, period, ["de_tanf_gross_earned_income"])
        work_expense = spm_unit("de_tanf_earned_income_deduction", period)
        dependent_care = spm_unit("de_tanf_dependent_care_deduction", period)
        return max_(gross_earned - work_expense - dependent_care, 0)
