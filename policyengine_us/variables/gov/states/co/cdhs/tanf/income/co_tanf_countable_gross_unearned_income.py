from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.cdhs.tanf.income.co_tanf_current_child_support_received import (
    cents,
)


class co_tanf_countable_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Colorado TANF countable gross unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        gross_unearned = other_unearned_income(spm_unit, period, parameters)
        child_support = spm_unit("co_tanf_countable_child_support", period)
        return gross_unearned + cents(child_support)


def other_unearned_income(spm_unit, period, parameters):
    sources = parameters(period).gov.states.co.cdhs.tanf.income.unearned
    amounts = [cents(spm_unit.members(source, period)) for source in sources]
    return spm_unit.sum(np.sum(amounts, axis=0, dtype=np.float64))
