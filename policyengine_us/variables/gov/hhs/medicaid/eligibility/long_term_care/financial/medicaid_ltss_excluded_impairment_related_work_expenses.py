from policyengine_us.model_api import *


class medicaid_ltss_excluded_impairment_related_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS claimant-qualified impairment-related work expenses"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Derives the impairment-related work expenses available for an "
        "ordinary Delaware earned-income budget. The person must meet "
        "the disability criteria without blindness and either be under "
        "65 or have received qualifying disability payments for the "
        "month before age 65 (20 CFR 416.1112(c)(6)). The screen has no "
        "input for the blind work expenses in 20 CFR 416.1112(c)(8) and "
        "deducts none. Expenses are capped "
        "at this person's work income remaining outside a qualified "
        "income trust. Individual and couple budgets further cap the "
        "deduction at earnings left after the $20 and $65 exclusions; "
        "expenses cannot reduce unearned income. Disability, blindness, "
        "and age use the existing annual facts."
    )
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-0976.htm",
    )

    def formula(person, period, parameters):
        disabled = person("meets_ssi_disability_criteria", period.this_year)
        blind = person("is_blind", period.this_year)
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        below_aged_threshold = person("age", period.this_year) < aged_threshold
        state = person.household("state_code", period)
        qualifying_prior_receipt = person(
            "medicaid_ltss_received_disability_payments_before_age_65", period
        ) | (
            (state == state.possible_values.PA)
            & person("pa_medicaid_ltss_prior_disability_medicaid_before_age_65", period)
        )
        eligible = disabled & ~blind & (below_aged_threshold | qualifying_prior_receipt)
        expenses = max_(
            person("medicaid_ltss_impairment_related_work_expenses", period), 0
        )
        earned = person("medicaid_ltss_qit_adjusted_earned_income", period)
        return where(eligible, min_(expenses, earned), 0)
