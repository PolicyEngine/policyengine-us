from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_need_based_pension import (
    ssi_need_based_pension,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_countable_income_monthly import (
    _countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_counts_pay_by_month import (
    PAY,
    ssi_income_in_month,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_attainment_month,
    ssi_age_reached,
    ssi_payment_deferred,
)


def winter_pay(person, november, december):
    """Require both months for each reported source, including explicit zeros."""
    prior = november.this_year
    known = np.zeros(person.count, dtype=bool)
    incomplete = np.zeros(person.count, dtype=bool)
    for entry, (annual, _, _) in PAY.items():
        first = reported(person, entry, november)
        last = reported(person, entry, december)
        both = (
            first
            & last
            & (person(entry, november) >= 0)
            & (person(entry, december) >= 0)
        )
        known |= both
        incomplete |= ~both & (first | last | (person(annual, prior) > 0))
    return known & ~incomplete, incomplete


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
    benefits = "monthly_unemployment_compensation"
    prior = november.this_year
    history, incomplete = winter_pay(person, november, december)
    other_earnings = 0
    if np.any(history):
        # SSI earnings already include the section 411(a)(11) deduction.
        other_earnings = (
            person("ssi_earned_income", prior).astype(float)
            - person("employment_income", prior)
        ) / MONTHS_IN_YEAR
        incomplete |= history & (
            (other_earnings < 0)
            | (person("pre_tax_health_insurance_premiums", prior) > 0)
            | (
                person("ssi_unearned_income", prior)
                != person("total_unemployment_compensation", prior)
            )
            | (
                person("ssi_unearned_income", year)
                != person("total_unemployment_compensation", year)
            )
            | (
                (
                    person("ssi_earned_income", year)
                    - person("employment_income", year)
                    > 0
                )
                & (other_earnings == 0)
                & ~reported(person, "self_employment_income", prior)
            )
        )
        history &= ~incomplete
    dated = monthly & history
    # An age award this year or a reported refusal last year establishes a
    # fresh cycle even if the previous pay amounts are missing.
    declined = reported(person, "takes_up_ssi_if_eligible", prior) & ~person(
        "takes_up_ssi_if_eligible", prior
    )
    age_known = reported(person, "age", prior)
    prior_age = where(age_known, person("age", prior), person("age", year) - 1)
    threshold = parameters(prior).gov.ssa.ssi.eligibility.aged_threshold
    continuing_status = (
        ~reported(person, "is_blind", prior) & person("is_blind", year)
    ) | (
        ~reported(person, "meets_ssi_disability_criteria", prior)
        & ~reported(person, "is_ssi_disabled", prior)
        & person("is_ssi_disabled", year)
    )
    status_known = reported(person, "is_ssi_aged_blind_disabled", prior)
    prior_status = person("is_ssi_aged_blind_disabled", prior) | (
        ~status_known & (continuing_status | (~age_known & (prior_age >= threshold)))
    )

    def birthday_part(name):
        value = person(name, prior)
        return where(value > 0, value, person(name, year))

    birth_month = birthday_part("social_security_birth_month")
    birth_day = birthday_part("social_security_birth_day")
    # 20 CFR 416.120(c)(4): the day before a first-day birthday
    # falls in the preceding month. Preserve the normal test for full dates.
    inferred = (
        (np.floor(prior_age) == threshold)
        & (birth_month > 0)
        & (birth_month <= 12)
        & (
            ~age_known
            | (person("social_security_birth_month", prior) == 0)
            | ((person("social_security_birth_day", prior) == 0) & (birth_day == 1))
        )
        & ~status_known
        & ~person("is_blind", prior)
        & ~person("is_ssi_disabled", prior)
        & ~person("ssi_claim_is_joint", prior)
    )
    attained = where(
        continuing_status,
        -1,
        where(
            inferred,
            birth_month - (birth_day == 1),
            ssi_age_attainment_month(person, prior, parameters),
        ),
    )
    january_start = (
        (attained == 12)
        | ((ssi_age_attainment_month(person, year, parameters) == 0) & ~age_known)
    ) & parameters(december).gov.ssa.ssi.payment_starts_month_after_eligibility
    dated |= monthly & (
        declined
        | january_start
        | ~ssi_age_reached(person, year.first_month, parameters)
        | ssi_payment_deferred(person, year.first_month, parameters)
    )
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
        # An unallocated annual amount cannot replace the reductions before
        # the stop. After the stop a new budget no longer needs that winter.
        dated |= monthly & (stopped_before | (interrupted & ~paid_early & ~incomplete))
    if not np.any(dated):
        return current

    def winter_income(month, omit_wages=False, omit_benefits=False):
        earned = where(omit_wages, 0, max_(person(wages, month), 0))
        unearned = where(omit_benefits, 0, max_(person(benefits, month), 0))
        return _apply_ssi_exclusions_monthly(
            earned + other_earnings, unearned, parameters, month
        )

    def budget(month):
        if month.start.year == year.start.year:
            income = person("ssi_countable_income_monthly", month)
            eligible = person("is_ssi_eligible", month) & (
                income < person("ssi_amount_if_eligible", month)
            )
            return income, eligible & ~ssi_payment_deferred(person, month, parameters)
        if month.start.month == 10:
            # Only known October receipts can prove a stop. A missing
            # source cannot reduce the income already established.
            income = winter_income(
                month,
                ~reported(person, wages, month),
                ~reported(person, benefits, month),
            )
        else:
            income = winter_income(month)
        waits = parameters(month).gov.ssa.ssi.payment_starts_month_after_eligibility
        eligible = (
            ~declined
            & ~january_start
            & prior_status
            & (month.start.month >= attained + waits)
            & ~person("ssi_public_institution_exclusion_applies", month)
            & (income < parameters(month).gov.ssa.ssi.amount.individual)
        )
        return income, eligible

    def recurring(income, month, first):
        # 42 USC 1382(c)(9), POMS SI 02005.005 A.4. As for in-kind
        # support, a zero in the next month indicates the source ended.
        # Reapply exclusions to the remaining sources only.
        following = month.offset(1)

        def ended(entry):
            final = first & (person(entry, month) > 0)
            stopped = person(entry, following) == 0
            if month == december and np.any(final & ~stopped):
                # A household with only the other source next year need
                # not supply twelve monthly zeros for the one that ended.
                absent = person(PAY[entry][0], year) == 0
                for receipt in year.get_subperiods(MONTH):
                    absent &= ~(
                        reported(person, entry, receipt) & (person(entry, receipt) > 0)
                    )
                stopped |= absent
            return final & stopped

        omit_wages = ended(wages)
        omit_benefits = ended(benefits)
        omit = omit_wages | omit_benefits
        if not np.any(omit):
            return income
        if month.start.year != year.start.year:
            remaining = winter_income(month, omit_wages, omit_benefits)
        else:
            remaining = _countable_income(
                person,
                month,
                parameters,
                ssi_need_based_pension(person, month),
                earned_income=ssi_income_in_month(person, month, wages)
                - where(omit_wages, person(wages, month), 0),
                unearned_income=ssi_income_in_month(person, month, benefits)
                - where(omit_benefits, person(benefits, month), 0),
            )
        return where(omit, remaining, income)

    earlier, continuous = budget(period.offset(-2))
    previous, continuing = budget(period.offset(-1))
    previous = recurring(previous, period.offset(-1), dated & continuing & ~continuous)
    # In January an October stop or age deferral makes November first.
    if np.any(dated & continuing & continuous):
        _, before = budget(period.offset(-3))
        earlier = recurring(
            earlier, period.offset(-2), dated & continuing & continuous & ~before
        )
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
