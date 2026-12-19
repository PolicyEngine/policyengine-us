from policyengine_us.model_api import *


class oh_owf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF dependent care deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    # PDF pages 10-11 of the May 2017 rule.
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5101/1/23/5101$1-23-20_20170501.pdf#page=10",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
    )
    documentation = (
        "The deduction uses verified private payments dated May 2017 onward."
    )

    def formula_2017_05_01(spm_unit, period, parameters):
        child_care = spm_unit("oh_owf_verified_private_child_care", period)
        person = spm_unit.members
        adult_care = person("oh_owf_verified_private_adult_care", period)
        incapable = person("is_incapable_of_self_care", period.this_year)
        return max_(child_care, 0) + spm_unit.sum(max_(adult_care, 0) * incapable)
