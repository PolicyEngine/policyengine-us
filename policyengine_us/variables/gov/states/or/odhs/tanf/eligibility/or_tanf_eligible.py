from policyengine_us.model_api import *


class or_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF eligible"
    documentation = (
        "Eligibility for the regular monthly Oregon TANF grant. From July 2022 "
        "the grant must also reach the minimum benefit."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070",
        # PDF pages 16-17, 21-22
        "https://ch461rules.odhs.oregon.gov/historical/461-135-0070_history.pdf#page=16",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-110-0750",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        has_citizen = spm_unit.any(
            person("is_citizen_or_legal_immigrant", period.this_year)
        )
        income_eligible = spm_unit("or_tanf_income_eligible", period)
        resources_eligible = spm_unit("or_tanf_resources_eligible", period)
        return demographic_eligible & has_citizen & income_eligible & resources_eligible

    def formula_2014_08_01(spm_unit, period, parameters):
        person = spm_unit.members
        pregnant = person("or_tanf_pregnant", period)
        late_pregnancy = person("or_tanf_late_pregnancy", period)
        # A pregnant person's family needs a dependent child or a late pregnancy.
        demographic_eligible = where(
            spm_unit.any(pregnant),
            spm_unit.any(person("or_tanf_dependent_child", period))
            | spm_unit.any(pregnant & late_pregnancy),
            spm_unit("is_demographic_tanf_eligible", period),
        )
        has_eligible_member = spm_unit.any(
            person("or_tanf_benefit_group_member", period)
            & person("or_tanf_citizenship_eligible_person", period)
        )
        income_eligible = spm_unit("or_tanf_income_eligible", period)
        resources_eligible = spm_unit("or_tanf_resources_eligible", period)
        return (
            demographic_eligible
            & has_eligible_member
            & income_eligible
            & resources_eligible
        )

    def formula_2022_07_01(spm_unit, period, parameters):
        # The minimum was paragraph (1)(c) in July 2022 and is (1)(b) in the
        # February 2023 and later editions.
        p = parameters(period).gov.states["or"].odhs.tanf
        eligible = or_tanf_eligible.formula_2014_08_01(spm_unit, period, parameters)
        grant = spm_unit("or_tanf_calculated_grant", period)
        return eligible & (grant >= p.minimum_benefit)
