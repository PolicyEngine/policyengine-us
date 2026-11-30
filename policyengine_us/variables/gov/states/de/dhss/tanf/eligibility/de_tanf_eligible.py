from policyengine_us.model_api import *


class de_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware TANF"
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=13",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        age = spm_unit.members("age", period.this_year)
        is_student = spm_unit.members("is_in_secondary_school", period)
        child_age_limit = p.hhs.tanf.cash.eligibility.age_limit
        child_eligible = age < where(
            is_student, child_age_limit.student, child_age_limit.non_student
        )

        is_pregnant = spm_unit.members("is_pregnant", period.this_year)
        pregnancy_month = spm_unit.members("current_pregnancy_month", period)
        due_month = p.states.de.dhss.tanf.eligibility.pregnancy_month
        pregnancy_eligible = is_pregnant & (pregnancy_month >= due_month)
        demographic_eligible = spm_unit.any(child_eligible | pregnancy_eligible)

        # Delaware follows federal immigration rules
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        # State-specific eligibility tests
        gross_income_eligible = spm_unit("de_tanf_gross_income_eligible", period)
        net_income_eligible = spm_unit("de_tanf_net_income_eligible", period)
        resources_eligible = spm_unit("de_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
            & resources_eligible
        )
