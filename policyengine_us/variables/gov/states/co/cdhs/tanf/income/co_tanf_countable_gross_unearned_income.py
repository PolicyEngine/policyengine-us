from policyengine_us.model_api import *


class co_tanf_countable_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF countable gross unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.co.cdhs.tanf.income
        gross_unearned = add(spm_unit, period, p.unearned)
        child_support = spm_unit("co_tanf_countable_child_support", period)
        return gross_unearned + child_support
