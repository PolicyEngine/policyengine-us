from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_gross_earned_income import (
    counted_income,
)


class tx_tanf_child_support_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas TANF child support deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions#a-1422-75-disregard-deduction",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        # Up to $75/month in child support can be deducted per household
        p = parameters(period).gov.states.tx.tanf.income
        child_support = spm_unit.sum(
            counted_income(spm_unit.members, period, ["child_support_received"])
        )

        return min_(child_support, p.deductions.child_support)
