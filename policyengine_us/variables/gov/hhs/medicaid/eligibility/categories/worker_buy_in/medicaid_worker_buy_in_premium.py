from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._state_rules import (
    StateRules,
    budget_size,
    monthly_guideline,
)


class medicaid_worker_buy_in_premium(Variable):
    value_type = float
    entity = Person
    label = "Monthly premium for a state Medicaid buy-in for workers with disabilities"
    unit = USD
    definition_period = MONTH
    documentation = (
        "What the state would bill an eligible worker, before the worker decides "
        "to enroll. Arkansas, Florida, Hawaii, South Carolina and South Dakota "
        "charge no premium."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396o#g",
        "https://www.law.cornell.edu/uscode/text/42/1396o#j",
    )

    def formula(person, period, parameters):
        eligible = person("medicaid_worker_buy_in_eligible", period)
        if not eligible.any():
            return np.zeros(eligible.shape)

        rule = StateRules(person, period, parameters)
        year = period.this_year
        earnings = person("medicaid_worker_buy_in_earnings", period)
        unearned = max_(person("ssi_unearned_income", period), 0)
        income = person("medicaid_worker_buy_in_countable_income", period)
        size = budget_size(person, period, parameters, rule)
        guideline = monthly_guideline(person, period, parameters, rule, size)
        uses_gross = rule("premium_uses_gross_income", False)
        share = where(uses_gross, earnings + unearned, income) / guideline
        premium = (
            rule.premium_band("premium_amount", share)
            + rule.premium_band("premium_rate", share) * income
        )

        # Idaho replaces the flat premium with a share of the excess income.
        excess_rate = rule("premium_excess_rate", 0)
        excess = max_(income - rule("premium_excess_fpl", 0) * guideline, 0)
        premium = where((excess_rate > 0) & (excess > 0), excess_rate * excess, premium)
        # Wyoming charges a share of gross income.
        counted_unearned = max_(unearned - rule("premium_unearned_exclusion", 0), 0)
        premium = premium + rule("premium_gross_rate", 0) * (
            earnings + counted_unearned
        )

        postpartum = person("is_pregnant_for_medicaid_nfc", year) & ~person(
            "is_pregnant", year
        )
        exempt = (
            person("is_american_indian_or_alaska_native_for_medicaid_ce", year)
            | (person("age_in_month", period) < rule("premium_min_age", 0))
            | (rule("premium_waived_postpartum", False) & postpartum)
        )
        return where(eligible & ~exempt, premium, 0)
