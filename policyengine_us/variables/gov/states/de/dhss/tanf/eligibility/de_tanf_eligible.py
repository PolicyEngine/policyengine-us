from policyengine_us.model_api import *


class de_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware TANF"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        # PDF pages 37-38
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=37",
        "https://dhss.delaware.gov/dss/division-of-social-services/temporary-assistance-for-needy-families-tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.eligibility
        person = spm_unit.members
        # DSSM 3027 and 3027.1: a child under 18, or an 18-year-old full-time
        # student who will graduate before 19.
        # Candidate: us-de:tanf-student-child-age
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period.this_year) & person(
            "de_tanf_meets_student_rule", period
        )
        age_limit = where(student, limit.student, limit.non_student)
        eligible_child = person("age_in_month", period) < age_limit
        # An applicant without children qualifies from the ninth month. The
        # entered month carries forward until another entry replaces it.
        due_soon = person("is_pregnant", period.this_year) & (
            person("current_pregnancy_month", period) >= p.pregnancy_month
        )
        demographic_eligible = spm_unit.any(eligible_child | due_soon)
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
            & ~spm_unit("de_tanf_earned_income_disregard_suspended", period)
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
            & resources_eligible
        )
