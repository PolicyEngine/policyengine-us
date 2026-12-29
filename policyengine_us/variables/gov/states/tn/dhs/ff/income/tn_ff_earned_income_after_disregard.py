from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    is_dependent_child,
)
from policyengine_us.variables.gov.states.tn.dhs.ff.income._income import (
    group_earnings,
    net_earnings,
)


class tn_ff_earned_income_after_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First earned income after disregard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TN
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20081124.pdf#page=19"

    def formula(spm_unit, period, parameters):
        # Before July 2010 use the existing monthly TANF inputs.
        gross = spm_unit.members("tanf_gross_earned_income", period)
        earnings = np.rint(gross.astype(float) * 100) / 100
        person = spm_unit.members
        child = is_dependent_child(person, period, parameters)
        return spm_unit.sum(net_earnings(person, period, parameters, child, earnings))

    def formula_2010_07_01(spm_unit, period, parameters):
        return group_earnings(spm_unit, period, parameters, net=True)
