from policyengine_us.model_api import *


class co_ccap_childcare_charges(Variable):
    value_type = float
    entity = Person
    label = "Child care charges before Colorado CCAP reimbursement"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        childcare = person("pre_subsidy_childcare_expenses", period, options=[DIVIDE])
        spm_unit = person.spm_unit
        attributed = spm_unit(
            "co_ccap_aggregate_childcare_for_eligible_children", period
        )
        if not np.any(attributed):
            return childcare

        total = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period, options=[DIVIDE]
        )
        count = spm_unit("co_ccap_eligible_children", period)
        eligible = person("co_ccap_child_eligible", period)
        return where(attributed, total / max_(count, 1) * eligible, childcare)


def co_ccap_eligible_charges(person, period, childcare):
    after_school = person("after_school_expenses", period, options=[DIVIDE])
    eligible = person("co_ccap_child_eligible", period)
    return (childcare + after_school) * eligible
