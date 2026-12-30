from policyengine_us.model_api import *


class ga_tanf_deemed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF income deemed from an ineligible parent or spouse"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1626/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1630/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        balance = spm_unit("ga_tanf_responsibility_budget_balance", period)
        return max_(balance, 0)
