from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    net_income,
    poverty,
)


class oh_medicaid_worker_earnings_exclusion(Variable):
    entity = Person
    value_type = float
    label = "Ohio earnings exclusion allocated to this month"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Assume no carry-in from an earlier exclusion period. Apply the "
        "available allowance after the SSI test only to the extent needed. "
        "Supply the actual amount if the twelve-month window began in a prior "
        "year."
    )
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160%3A1-5-03",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-5-04",
    )
    defined_for = StateCode.OH

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.OH
        remaining = np.full(person.count, p.earned_exclusion_annual, dtype=float)
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month]:
            earned = max_(person("medicaid_worker_buy_in_earnings", month), 0)
            other = max_(person("medicaid_worker_buy_in_unearned_income", month), 0)
            # Both rules, (D)(1)(c)(ii). An ineligible month cannot
            # consume the earnings allowance needed in later months.
            age = person("monthly_age", month)
            resources = person("medicaid_worker_buy_in_resources", month)
            improved = person("medicaid_worker_buy_in_medically_improved", month)
            hours = person("medicaid_worker_buy_in_hours", month)
            wage = parameters(month).gov.dol.minimum_wage
            disabled = (
                person("meets_ssi_disability_criteria", period.this_year)
                | person("is_blind", period.this_year)
                | (person("social_security_disability", month) > 0)
            )
            status = where(
                improved,
                (age < p.senior_age)
                & (hours >= p.improved_hours)
                & (earned >= hours * wage),
                disabled & (earned > 0),
            )
            available = status & (age >= p.min_age) & (resources <= p.resources[0])
            countable = np.floor(net_income(person, month, parameters, earned, other))
            general = parameters(month).gov.ssa.ssi.income.exclusions.general
            net_earnings = max_(countable - max_(other - general, 0), 0)
            excess = max_(
                countable - poverty(1, "OH", p, month, parameters) * p.income_fpl, 0
            )
            used = where(available, min_(remaining, min_(excess, net_earnings)), 0)
            remaining = remaining - used
        return used
