from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    net_income,
    ohio_eligible_except_income,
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
            earned = max_(
                worker_value(
                    person, month, parameters, "medicaid_worker_buy_in_earnings"
                ),
                0,
            )
            other = max_(
                worker_value(
                    person, month, parameters, "medicaid_worker_buy_in_unearned_income"
                ),
                0,
            )
            countable = np.floor(net_income(person, month, parameters, earned, other))
            general = parameters(month).gov.ssa.ssi.income.exclusions.general
            net_earnings = max_(countable - max_(other - general, 0), 0)
            ceiling = np.ceil(
                np.round(poverty(1, "OH", p, month, parameters) * p.income_fpl, 6)
            )
            excess = max_(countable - ceiling, 0)
            # Rule 5160:1-5-03(D)(1)(c)(ii). A month failing another
            # eligibility test cannot start or consume the annual allowance.
            qualifies = ohio_eligible_except_income(person, month, parameters, earned)
            used = where(qualifies, min_(remaining, min_(excess, net_earnings)), 0)
            remaining = remaining - used
        return used
