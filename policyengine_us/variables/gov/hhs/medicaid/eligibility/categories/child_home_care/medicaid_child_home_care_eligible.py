from policyengine_us.model_api import *


class medicaid_child_home_care_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Medicaid at home under child institutional rules"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.225",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_3",
    )
    documentation = "Annual eligibility screen for a child living outside an institution. Requires a verified state review, level of care, home safety and cost findings. It does not assign waiver slots or calculate parental premiums. The general Medicaid enrollment rules apply separately."

    def formula_2026(person, period, parameters):
        reviewed = person("medicaid_child_home_care_state_review_met", period)
        if not reviewed.any():
            return False
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_home_care
        state = person.household("state_code_str", period)
        disabled = person("is_ssi_disabled", period)
        blind = (state == "ID") & person("is_blind", period)
        return (
            reviewed
            & (person("age", period) < p.age_limit)
            & (disabled | blind)
            & person("medicaid_child_home_care_level_of_care_met", period)
            & person("medicaid_child_home_care_safe_at_home", period)
            & person("medicaid_child_home_care_cost_effective", period)
            & person("medicaid_child_home_care_financially_eligible", period)
            & person("is_federal_medicaid_immigration_status_eligible", period)
        )
