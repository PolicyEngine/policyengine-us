from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._state_rules import (
    StateRules,
    counted_relatives,
    net_income,
)


class medicaid_worker_buy_in_countable_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Monthly countable income for a Medicaid buy-in for workers with disabilities"
    )
    unit = USD
    definition_period = MONTH
    documentation = (
        "Income after SSI's monthly exclusions, with each state's own changes. "
        "Some states add a spouse's or minor children's income first."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1112",
        "https://www.law.cornell.edu/cfr/text/20/416.1124",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
    )

    def formula(person, period, parameters):
        rule = StateRules(person, period, parameters)
        _, relatives_unearned, relatives_earned = counted_relatives(
            person, period, parameters, rule
        )
        own_unearned = person("ssi_unearned_income", period) - where(
            rule("excludes_disability_benefits", False),
            person("social_security_disability", period),
            0,
        )
        unearned = max_(own_unearned, 0) + relatives_unearned
        unearned = where(rule("excludes_unearned_income", False), 0, unearned)
        earned = person("medicaid_worker_buy_in_earnings", period) + relatives_earned
        income = net_income(person, period, parameters, rule, unearned, earned)

        # Pretax premiums are already out of SSI's wages.
        plan_premiums = max_(
            person("health_insurance_premiums_without_medicare_part_b", period), 0
        )
        deducts_premiums = rule("deducts_employer_plan_premiums", False)
        covered_by_plan = person("has_esi", period.this_year)
        return max_(
            income
            - where(
                deducts_premiums & covered_by_plan,
                person.marital_unit.sum(plan_premiums),
                0,
            ),
            0,
        )
