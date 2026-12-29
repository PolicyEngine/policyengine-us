import numpy as np

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    has_new_history,
    has_weeks_entered,
    is_last_years_claim,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    with_start_days,
)

# K.S.A. 44-703(d): a benefit year lasts "one full year". So one that is still running on
# January 1 began at most 366 days before.
LONGEST_BENEFIT_YEAR_DAYS = 366

# The inputs that say whether an earlier benefit year came before the claim. Either is
# enough.
EARLIER_YEAR = (
    "unemployment_insurance_has_prior_benefit_year",
    "unemployment_insurance_received_in_prior_benefit_year",
)

# The claim history ends on the day the claim was filed, as ks_ui says.
CLAIM_HISTORY = (
    *EARLIER_YEAR,
    "unemployment_insurance_insured_wages_since_prior_benefit_year",
    "unemployment_insurance_wages_since_prior_benefit_year",
)

# The wages left if the claim history takes some away.
WAGES_LEFT = (
    "ks_ui_high_quarter_wages_after_removal",
    "ks_ui_base_period_wages_after_removal",
    "ks_ui_quarters_with_wages_after_removal",
)

# Kansas's variables that depend on the day the benefit year began, each after the
# ones it reads.
READ_THE_START_DAY = (
    "ks_ui_max_weeks",
    "ks_ui_weekly_benefit_amount_with_all_wages",
    "ks_ui_meets_requalifying_test",
    "ks_ui_weekly_benefit_amount",
    "ks_ui_monetarily_eligible",
    "ks_ui_weekly_payable",
    "ks_ui_maximum_benefit_amount",
)


def leaves_out_insured_wages(person, period):
    """Return whether last year's inputs leave out insured wages that this year's have.

    One claim has the same insured wages since an earlier benefit year in both years,
    because they end on the day the claim was filed. So they can't be zero last year and
    above zero this year.
    """
    wages = "unemployment_insurance_insured_wages_since_prior_benefit_year"
    return (person(wages, period) > 0) & (person(wages, period.last_year) <= 0)


def valid_paid_weeks(person, period, amount):
    """A positive payment cannot exceed the full rate times the stated weeks."""
    count = person("ks_ui_weeks_already_paid_reported", period)
    rate = person("ks_ui_weekly_benefit_amount", period)
    return (
        (amount > 0)
        & (count > 0)
        & (count <= person("ks_ui_max_weeks", period))
        & (amount <= count * rate)
    )


def is_year_entered(person, year):
    """Return whether each person's inputs give weeks out of work or a benefit.

    A zero can be a blank, as has_weeks_entered says. So only a benefit above zero
    counts. Without weeks, it needs a valid paid count or no weekly earnings. A week
    with earnings can have paid the full or a reduced amount, so the dollars alone don't
    show how many weeks there were.
    """
    is_entered = has_weeks_entered(person, year)
    if has_input_for_period(person.simulation, "ks_ui", year):
        paid_full_weeks = person("ks_ui_gross_weekly_earnings", year) <= 0
        paid = person("ks_ui", year)
        counted = valid_paid_weeks(person, year.offset(1), paid)
        is_entered = is_entered | ((paid_full_weeks | counted) & (paid > 0))
    return is_entered


def continues_last_years_claim(person, period):
    """Return whether each claim began earlier and last year's inputs describe it.

    They describe no claim if last year's start day is blank, or if they give neither
    weeks out of work nor a benefit for last year (see is_year_entered).
    """
    return is_last_years_claim(
        person, period, LONGEST_BENEFIT_YEAR_DAYS, is_entered=is_year_entered
    )


def has_earnings_without_weeks(person, year):
    """Return whether each person's inputs give weekly earnings but no weeks out of work.

    Zero weeks count as left out, as has_weeks_entered says.
    """
    earnings = "ks_ui_gross_weekly_earnings"
    has_earnings = has_input_for_period(person.simulation, earnings, year)
    lacks_weeks = ~has_weeks_entered(person, year)
    return has_earnings & (person(earnings, year) > 0) & lacks_weeks


def leaves_out_last_years_weeks(person, period):
    """Return whether last year has the claim's start day and earnings, but not its weeks.

    Then its earnings show what a week with earnings paid, but not how many such weeks
    there were.
    """
    return is_last_years_claim(
        person,
        period,
        LONGEST_BENEFIT_YEAR_DAYS,
        is_entered=has_earnings_without_weeks,
    )


def leaves_paid_weeks_open(person, period):
    """Return whether nothing shows how many weeks paid an amount entered as paid.

    That is so if last year has weekly earnings but a blank start day. A week with
    earnings can have paid a reduced amount (K.S.A. 44-704(f)). But last year's weeks and
    earnings can be those of an earlier claim, so they don't settle the number. Without
    weekly earnings for last year, the amount in ks_ui_benefits_already_paid_reported
    counts as full payments.
    """
    start_day = person("unemployment_insurance_benefit_year_start_day", period)
    paid = person("ks_ui_benefits_already_paid_reported", period)
    was_paid = (start_day < 0) & (paid > 0) & ~valid_paid_weeks(person, period, paid)
    last_year = period.last_year
    earnings = "ks_ui_gross_weekly_earnings"
    if (
        last_year.start.year < FIRST_MODELED_YEAR
        or not np.any(was_paid)
        or not has_input_for_period(person.simulation, earnings, last_year)
    ):
        return np.zeros_like(was_paid)
    last_day = person("unemployment_insurance_benefit_year_start_day", last_year)
    return was_paid & (last_day == 0) & (person(earnings, last_year) > 0)


def read_last_year(person, period, parameters, name, same_claim):
    """Return last year's ``name``, right for claims that run over from last year.

    ``same_claim`` marks them. A claim's history ends on the day it was filed. So a
    history that is entered only for this year counts for last year too, with the wages
    it leaves. The same goes for the insured wages since the earlier benefit year.
    """
    last_year = period.last_year
    value = person(name, last_year)
    start_day = person("unemployment_insurance_benefit_year_start_day", last_year)
    lacks_history = has_new_history(
        person, period, EARLIER_YEAR
    ) | leaves_out_insured_wages(person, period)
    is_incomplete = (
        same_claim
        & lacks_history
        & (start_day > 0)
        & (person.household("state_code_str", last_year) == "KS")
    )
    if not np.any(is_incomplete):
        return value
    completed = with_start_days(
        person,
        last_year,
        parameters,
        (
            *READ_THE_START_DAY,
            "ks_ui_benefits_already_paid",
            "ks_ui_weeks_already_paid",
            "ks_ui_waiting_weeks",
            "ks_ui",
        ),
        np.where(is_incomplete, start_day, 0),
        {entry: person(entry, period) for entry in (*CLAIM_HISTORY, *WAGES_LEFT)},
    )
    return np.where(is_incomplete, completed[name], value)


def shows_time_before_this_year(person, period, parameters):
    """Return whether the inputs show what happened to each claim before January 1.

    They do if the claim was paid by then, or if last year's inputs describe the
    same claim, with its weeks out of work and wages that meet the wage tests.
    """
    is_shown = person("ks_ui_benefits_already_paid", period) > 0
    same_claim = continues_last_years_claim(person, period)
    if np.any(same_claim):
        was_eligible = read_last_year(
            person, period, parameters, "ks_ui_monetarily_eligible", same_claim
        )
        has_weeks = has_weeks_entered(person, period.last_year)
        is_shown = is_shown | (same_claim & has_weeks & was_eligible)
    return is_shown
