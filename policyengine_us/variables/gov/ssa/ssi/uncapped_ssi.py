from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_counts_pay_by_month import (
    PAY,
)


def payment_income(person, period, parameters, current, amount):
    """Keep current eligibility, then date the payment under 416.420(a)-(b)."""
    year = period.this_year
    if year.start.year < FIRST_MODELED_YEAR or not any(
        has_input_for_period(person.simulation, name, period) for name in PAY
    ):
        return current
    monthly = person("ssi_counts_pay_by_month", year) & (current < amount)
    if not np.any(monthly):
        return current
    november = year.first_month.offset(-2)
    december = year.first_month.offset(-1)
    wages = "monthly_employment_income"
    history = np.zeros(person.count, dtype=bool)
    if year.start.year > FIRST_MODELED_YEAR:
        history = reported(person, wages, november) & reported(person, wages, december)
    if np.any(history):
        # Last winter's wages alone establish the budget only when there is
        # no other income to allocate. A blank (-1) is not a zero payment.
        prior = november.this_year
        history &= (person(wages, november) >= 0) & (person(wages, december) >= 0)
        history &= person("ssi_unearned_income", prior) == 0
        history &= person("ssi_earned_income", prior) == person(
            "employment_income", prior
        )
    dated = monthly & history
    if period.start.month > 2 and np.any(monthly & ~history):
        # Without winter entries retain the current-month approximation for
        # uninterrupted claims. An income stop breaks the link between the
        # two spells: earnings before the stop cannot reduce the restart.
        # Do not count January or February income twice when their
        # payments already used it in the absence of last year's entries.
        paid_early = np.zeros(person.count, dtype=bool)
        stopped_before = np.zeros(person.count, dtype=bool)
        interrupted = np.zeros(person.count, dtype=bool)
        for month in year.get_subperiods(MONTH):
            income = person("ssi_countable_income_monthly", month)
            stop = income >= person("ssi_amount_if_eligible", month)
            interrupted |= stop
            if month.start.month <= 2:
                paid_early |= (income > 0) & ~stop
            if month.start.month < period.start.month:
                stopped_before |= stop
        dated |= monthly & (stopped_before | (interrupted & ~paid_early))
    if not np.any(dated):
        return current

    def budget(month):
        if month.start.year == year.start.year:
            income = person("ssi_countable_income_monthly", month)
            eligible = person("is_ssi_eligible", month) & (
                income < person("ssi_amount_if_eligible", month)
            )
            return income, eligible
        income = _apply_ssi_exclusions_monthly(
            person(wages, month), 0, parameters, month
        )
        return income, income < parameters(month).gov.ssa.ssi.amount.individual

    earlier, continuous = budget(period.offset(-2))
    previous, continuing = budget(period.offset(-1))
    # After a gap the first month counts itself and the second counts
    # the first. From the third payment on, use the second prior month.
    return where(dated & continuing, where(continuous, earlier, previous), current)


class uncapped_ssi(Variable):
    value_type = float
    entity = Person
    label = "Uncapped SSI"
    unit = USD
    documentation = "Maximum SSI, less countable income (can be below zero)."
    definition_period = MONTH
    defined_for = "is_ssi_eligible"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382#b",
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.ecfr.gov/current/title-20/section-416.1163#p-416.1163(e)(2)",
    )

    def formula(person, period, parameters):
        amount = person("ssi_amount_if_eligible", period)
        countable_income = person("ssi_countable_income_monthly", period)
        countable_income = payment_income(
            person, period, parameters, countable_income, amount
        )
        uncapped = amount - countable_income
        # 20 CFR 416.1163(e)(2): 'Your SSI benefit under the deeming rules
        # cannot be higher than it would be if deeming did not apply.
        # Therefore, your benefit is the lesser of the amount computed under
        # the rules in paragraph (d)(2) of this section or the amount
        # remaining after we subtract only your own countable income from an
        # individual's Federal benefit rate.' Taking the lesser before the
        # zero floor keeps this consistent with the payment for programs
        # that read the shortfall below zero.
        without_deeming = person("uncapped_ssi_without_spousal_deeming", period)
        deeming_applies = person("is_ssi_spousal_deeming_applies_monthly", period)
        return where(deeming_applies, min_(uncapped, without_deeming), uncapped)
