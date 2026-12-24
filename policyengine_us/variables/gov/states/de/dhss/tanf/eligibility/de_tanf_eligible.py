from policyengine_us.model_api import *


class de_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Delaware TANF"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://delcode.delaware.gov/title31/c005/index.html#505",
        "https://dhss.delaware.gov/dss/division-of-social-services/temporary-assistance-for-needy-families-tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.eligibility
        person = spm_unit.members
        # 31 Del. C. 505(1) requires a child under 18.
        # Candidate: us-de:tanf-student-child-age
        eligible_child = person("age_in_month", period) < p.child_age_limit
        # An applicant without children qualifies from the ninth month.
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
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
            & resources_eligible
        )
