from policyengine_us.model_api import *


class or_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oregon TANF eligible"
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070"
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

    def formula_2023_08_31(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period)
        is_pregnant = person("is_pregnant", period)
        pregnancy_month = person("current_pregnancy_month", period)
        or_eligibility = p.gov.states["or"].odhs.tanf.eligibility
        has_late_pregnancy = spm_unit.any(
            is_pregnant & (pregnancy_month >= or_eligibility.minimum_pregnancy_month)
        )

        # Use the existing TANF age test for the dependent-child pathway.
        age = person("age", period.this_year)
        is_student = person("is_in_secondary_school", period)
        age_limit = p.gov.hhs.tanf.cash.eligibility.age_limit
        has_dependent_child = spm_unit.any(
            age < where(is_student, age_limit.student, age_limit.non_student)
        )
        relies_on_pregnancy = spm_unit.any(is_pregnant) & ~has_dependent_child
        meets_pregnancy_timing = ~relies_on_pregnancy | has_late_pregnancy
        return (
            or_tanf_eligible.formula(spm_unit, period, parameters)
            & meets_pregnancy_timing
        )
