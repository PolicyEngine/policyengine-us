from policyengine_us.model_api import *


class az_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program benefit"
    definition_period = MONTH
    defined_for = "az_ccap_eligible"
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-1227A.pdf",
        # R6-5-4925 and Appendix B, PDF pages 41 and 44.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=41",
    )

    def formula(spm_unit, period):
        person = spm_unit.members
        assisted_child = person("az_ccap_assisted_child", period)
        reimbursement = person("az_ccap_max_reimbursement", period)
        max_reimbursement = spm_unit.sum(where(assisted_child, reimbursement, 0))
        eligible_child = person("az_ccap_eligible_child", period)
        excluded_by_limit = eligible_child & ~assisted_child
        childcare_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        # Child expenses default to equal shares when only the family bill is reported.
        child_expenses = person("pre_subsidy_childcare_expenses", period)
        excluded_expenses = spm_unit.sum(
            where(excluded_by_limit, max_(child_expenses, 0), 0)
        )
        authorized_expenses = childcare_expenses - excluded_expenses
        copay = spm_unit("az_ccap_copay", period)
        return max_(min_(authorized_expenses, max_reimbursement) - copay, 0)
