from policyengine_us.model_api import *


class medicaid_child_buy_in_active(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Child Medicaid buy-in eligibility including continuous coverage"
    documentation = (
        "Use the regular monthly test when no approval date is known or an "
        "award has expired. A reported award or renewal protects the child "
        "for one year from its effective month unless an exception applies. "
        "Supply this monthly status directly for retroactive coverage or "
        "multiple eligibility periods in a single year."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_12",
        "https://www.law.cornell.edu/cfr/text/42/435.926",
        # PDF pages 4-8
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=4",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-107",
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        month = period.start.month
        state = person.household("state_code_str", year)
        supported = np.isin(state, ["CO", "IA", "LA", "ND", "TX"])
        if not supported.any():
            return False
        start = person("medicaid_child_buy_in_effective_month", year)
        end = person("medicaid_child_buy_in_termination_month", year)
        prior = person("medicaid_child_buy_in_effective_month", year.last_year)
        previous_end = person("medicaid_child_buy_in_termination_month", year.last_year)
        # A July award protects through June of the following year. An
        # award after a termination starts a new period of eligibility.
        carry = (prior > month) & (prior <= MONTHS_IN_YEAR) & (previous_end < prior)
        current = (start > 0) & (start <= month)
        terminated = (end > 0) & (end <= month) & ~(current & (start > end))
        protected = carry | current
        if protected.any():
            p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_buy_in
            age = person("monthly_age", period)
            birthday = (
                ((state == "ND") | (state == "TX"))
                & (age == p.age_limit)
                & person("medicaid_child_buy_in_turns_19", period)
            )
            protected &= (age < p.age_limit) | birthday
        # Do not infer months before a reported start, nor renew solely
        # because the previous award lasted through last month.
        screened = (start == 0) & person("medicaid_child_buy_in_eligible", period)
        return supported & ~terminated & (protected | screened)
