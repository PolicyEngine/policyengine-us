from policyengine_us.model_api import *


class or_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-140-0010",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=2",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        child_support_disregard = spm_unit("or_tanf_child_support_disregard", period)
        # Only the calculated federal sum includes signed support by
        # construction. A caller's gross amount is already a total.
        simulation = spm_unit.simulation
        branches = simulation._get_visible_branch_names()
        supplied = any(
            name == "tanf_gross_unearned_income"
            and branch in branches
            and input_period == period
            for name, branch, input_period in simulation._user_input_keys
        )
        if not supplied:
            support = spm_unit.members("child_support_received", period)
            gross_unearned = gross_unearned + spm_unit.sum(max_(-support, 0))
        countable_unearned = max_(gross_unearned - child_support_disregard, 0)
        return gross_earned + countable_unearned
