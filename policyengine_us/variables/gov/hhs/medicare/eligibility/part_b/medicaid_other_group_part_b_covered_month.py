from policyengine_us.model_api import *


class medicaid_other_group_part_b_covered_month(Variable):
    value_type = bool
    entity = Person
    label = "Month of other-group Medicaid coverage for Medicare Part B buy-in"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-407.47#p-407.47(d)",
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=44",
    )
    documentation = "Coverage under an eligible aged or disabled pathway outside the separate SSI and worker rules. Report coverage before the initial waiting period. Assume continuous coverage where no monthly information is supplied."

    def formula(person, period, parameters):
        # Reading calculated Medicaid enrollment here creates a cycle via
        # the net Part B premium and spenddown. Only use reported facts.
        sim = person.simulation

        active = person.filled_array(True)
        if has_input_for_period(sim, "is_medicaid_eligible", period.this_year):
            active &= person("is_medicaid_eligible", period.this_year)
        coverage = "medicaid_covered_in_month_if_enrolled"
        if has_input_for_period(sim, coverage, period):
            active &= person(coverage, period)
        name = "medicaid_category_monthly"
        if has_input_for_period(sim, name, period):
            category = person(name, period)
            group = category.possible_values
            active &= (
                (category == group.SENIOR_OR_DISABLED)
                | (category == group.MEDICALLY_NEEDY)
                | (category == group.SSI_RECIPIENT)
            )
        return active
