from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)


class dc_ccsp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "DC Child Care Subsidy Program (CCSP) benefit amount"
    definition_period = MONTH
    reference = "https://osse.dc.gov/subsidy"
    defined_for = "dc_ccsp_eligible"

    def formula(spm_unit, period, parameters):
        copay = spm_unit("dc_ccsp_copay", period)
        person = spm_unit.members
        maximum = person("dc_ccsp_maximum_subsidy_amount", period)
        payable = child_rule(
            person, period, "dc_ccsp_eligible", "dc_ccsp_payable_child"
        )
        maximum_payment = spm_unit.sum(where(payable, maximum, 0))
        pre_subsidy_childcare_expense = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expense = min_(pre_subsidy_childcare_expense, maximum_payment)
        return max_(capped_expense - copay, 0)
