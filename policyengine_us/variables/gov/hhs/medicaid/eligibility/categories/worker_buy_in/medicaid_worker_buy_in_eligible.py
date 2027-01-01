from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._state_rules import (
    StateRules,
    budget_size,
    deems_from_spouse,
    has_disability,
    monthly_guideline,
    net_income,
)


class medicaid_worker_buy_in_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for a state Medicaid buy-in for workers with disabilities"
    definition_period = MONTH
    documentation = (
        "Covers Arkansas, Colorado, Florida, Georgia, Hawaii, Idaho, Louisiana, "
        "Maryland, New Jersey, Oregon, South Carolina, South Dakota and Wyoming. "
        "California, Illinois and Mississippi have their own variables. "
        "Earnings never count against the disability test. The model doesn't "
        "know about temporary breaks from work, so a month without earnings "
        "doesn't qualify."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_A_ii_XIII",
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_A_ii_XV",
    )

    def formula(person, period, parameters):
        rule = StateRules(person, period, parameters)
        year = period.this_year
        earnings = person("medicaid_worker_buy_in_earnings", period)
        works_with_disability = (
            rule.covered & has_disability(person, period) & (earnings > 0)
        )
        if not works_with_disability.any():
            return works_with_disability

        age = person("age_in_month", period)
        in_facility = person("is_in_medicaid_facility", period)
        in_institution = in_facility | person("is_incarcerated", period)
        gets_waiver_services = (
            person("receives_medicaid_long_term_care_services", year) & ~in_facility
        )
        meets_status = (
            (age >= rule("min_age", 0))
            & (age < rule("age_limit", np.inf))
            & ~(rule("excludes_institution_residents", False) & in_institution)
            & (~rule("requires_waiver_services", False) | gets_waiver_services)
        )

        exclusive = rule("limits_are_exclusive", False)

        def within(amount, limit):
            return where(exclusive, amount < limit, amount <= limit)

        # States without a couple limit test only the worker's own resources. The
        # others test a couple's together, even if only the worker's income counts.
        size = budget_size(person, period, parameters, rule)
        married = person.marital_unit.nb_persons() > 1
        own_resources = max_(person("ssi_countable_resources", year), 0)
        couple_limit = rule("couple_resource_limit", 0)
        additional = rule("additional_member_resources", 0) * max_(size - 2, 0)
        shares_limit = (married | (size > 1)) & (couple_limit > 0)
        resources = where(
            shares_limit, person.marital_unit.sum(own_resources), own_resources
        )
        resource_limit = where(
            shares_limit,
            couple_limit + additional,
            rule("individual_resource_limit", np.inf),
        )

        ssi = parameters(period).gov.ssa.ssi
        gross_unearned = max_(person("ssi_unearned_income", period), 0)
        unearned = max_(gross_unearned - ssi.income.exclusions.general, 0)
        income = person("medicaid_worker_buy_in_countable_income", period)
        ssi_rate = ssi.amount.individual
        guideline = monthly_guideline(person, period, parameters, rule, size)
        single_guideline = monthly_guideline(person, period, parameters, rule, 1)

        def lower_limit(guideline_limit, ssi_limit):
            # States publish these limits in whole dollars, rounded up.
            return np.ceil(np.round(min_(guideline_limit, ssi_limit), 2))

        def income_limit(guideline):
            return lower_limit(
                rule("income_limit_fpl", np.inf) * guideline,
                rule("income_limit_ssi", np.inf) * ssi_rate,
            )

        # SSI deems a spouse's income only to a worker who qualifies without it.
        own_income = net_income(
            person, period, parameters, rule, gross_unearned, earnings
        )
        meets_income_limit = within(income, income_limit(guideline)) & (
            ~deems_from_spouse(person, period, rule)
            | within(own_income, income_limit(single_guideline))
        )
        unearned_limit = lower_limit(
            rule("unearned_income_limit_fpl", np.inf) * single_guideline,
            rule("unearned_income_limit_ssi", np.inf) * ssi_rate,
        )
        min_earnings = rule("min_earned_share", 0) * (earnings + gross_unearned)
        return (
            works_with_disability
            & meets_status
            & within(resources, resource_limit)
            & meets_income_limit
            & within(unearned, unearned_limit)
            & (earnings >= min_earnings)
        )
