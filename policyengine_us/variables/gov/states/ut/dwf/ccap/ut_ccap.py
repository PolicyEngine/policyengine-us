from numpy import trunc

from policyengine_us.model_api import *


class ut_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Utah CCAP benefit amount"
    definition_period = MONTH
    defined_for = "ut_ccap_eligible"
    reference = (
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-713",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R986-700-707",
    )

    def formula(spm_unit, period, parameters):
        # R986-700-713 limits each child's reimbursement to the lower of
        # the child's billed expenses and the applicable monthly payment cap.
        # Section 620-4 drops cents from the provider charge and the
        # participation cost before subtracting the family co-payment.
        person = spm_unit.members
        is_eligible_child = person("ut_ccap_eligible_child", period)
        payment_cap = person("ut_ccap_market_rate", period)
        pre_subsidy_expense = person("pre_subsidy_childcare_expenses", period)
        per_child_reimbursement = (
            trunc(min_(pre_subsidy_expense, payment_cap)) * is_eligible_child
        )
        total_reimbursement = spm_unit.sum(per_child_reimbursement)
        copay = spm_unit("ut_ccap_copay", period)
        net_payment = total_reimbursement - copay
        return where(net_payment >= 1, net_payment, 0)
