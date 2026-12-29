from policyengine_us.model_api import *


class or_tanf_eli_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF eligible for Exit Limit Increase (ELI) standards"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=268185"
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        # ELI applies when the family is enrolled in TANF and a benefit group
        # member has earned income.
        person = spm_unit.members
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        earned_income = person("tanf_gross_earned_income", period)
        in_benefit_group = person("or_tanf_benefit_group_member", period)
        return is_enrolled & (spm_unit.sum(earned_income * in_benefit_group) > 0)
