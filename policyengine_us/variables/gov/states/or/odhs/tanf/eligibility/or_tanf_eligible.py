from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._spouses import state_is_married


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
        year = period.this_year
        is_pregnant = person("is_pregnant", year)
        due_date = person("or_tanf_pregnancy_due_date", period)
        due_month = due_date.astype("datetime64[M]")
        month = np.datetime64(period.start.date, "M")
        has_reached_late_pregnancy = (due_date != np.datetime64(date.max)) & (
            month >= due_month - 1
        )
        has_waiver = person("or_tanf_late_pregnancy_waiver", period)
        has_eligible_pregnancy = spm_unit.any(
            is_pregnant & (has_reached_late_pregnancy | has_waiver)
        )

        age = person("age", year)
        is_student = person("is_in_secondary_school", period)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        meets_child_age_test = age < where(
            is_student, age_limit.student, age_limit.non_student
        )
        married_and_not_separated = state_is_married(person, year) & ~person(
            "is_separated", year
        )
        has_dependent_child = spm_unit.any(
            meets_child_age_test & ~married_and_not_separated
        )
        meets_pregnancy_requirement = (
            ~spm_unit.any(is_pregnant) | has_dependent_child | has_eligible_pregnancy
        )
        return (
            or_tanf_eligible.formula(spm_unit, period, parameters)
            & meets_pregnancy_requirement
        )
