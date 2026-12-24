"""Retired workers' own benefits for many workers and years in one call.

Tables in, a table out. Every amount comes from the household calculator's own
functions, under current law and before the earnings test. A row that the
calculator can't price carries one of ``REASONS`` and no amount, not a zero.

One shortfall has no reason: the calculator has no special minimum (42 U.S.C.
415(a)(1)(C)(i)) and none of the yearly pay thresholds that decide who gets it.
A worker with many years of low pay can be due more than this.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import math
from typing import Mapping

import numpy as np
import pandas as pd

from .cola import ColaEvent, apply_colas, read_parameter_events
from .history import (
    EARLIEST_HISTORY_ELIGIBILITY_YEAR,
    EarningsHistory,
    EarningsRecord,
    HistoryParameters,
    compute_history,
)
from .household import (
    SuppliedRecord,
    attainment_month,
    claiming_factor,
    full_retirement_age_months,
    month_number,
    month_string,
    rational,
    truncate_dime,
)
from .parameters import bend_points_at
from .pia import compute_pia


# Why a row has no amounts. If several reasons apply, the row carries one: a
# reason about the worker comes before a reason about the year asked for.
REASONS = {
    "reached_62_before_1984": (
        "The worker reached 62 before 1984. The computation of December 1978 can "
        "then give more (42 U.S.C. 415(a)(4)(B)(i)), and the calculator lacks it."
    ),
    "disability_not_known": (
        "The table doesn't say whether the worker was disabled before the claim."
    ),
    "disability_before_retirement": (
        "A disability benefit or period of disability before the claim can change "
        "the formula's year, the years that count and the lowest basic amount "
        "(42 U.S.C. 415(a)(2) and 415(b)(2))."
    ),
    "insured_not_known": (
        "The table doesn't say whether the worker was fully insured in the month of "
        "the claim or, for a claim after full retirement age, at that age."
    ),
    "not_insured": (
        "The worker isn't fully insured, so there is no benefit "
        "(42 U.S.C. 402(a)(1) and 414(a))."
    ),
    "claim_before_first_month": (
        "The claim is for a month before the first one that the worker spends "
        "entirely at age 62 (42 U.S.C. 402(a)(B))."
    ),
    "pay_from_claim_year_on": (
        "The worker has pay in or after the year of the claim. Such pay can raise "
        "the basic amount from the next January on (42 U.S.C. 415(f)(2)), and the "
        "calculator doesn't recompute it."
    ),
    "pay_missing": (
        "The pay table lacks a year from the first year of pay through the year "
        "before the claim, or has a later year without an amount."
    ),
    "pay_before_1951": (
        "Pay before 1951 can bring in an older formula if it gives more "
        "(42 U.S.C. 415(a)(4)(B)(ii) and 415(d)), and the calculator lacks it."
    ),
    "insured_but_average_pay_is_zero": (
        "The table says that the worker is fully insured, but the pay gives an "
        "average of zero. The quarters of coverage that insurance takes "
        "(42 U.S.C. 414(a)) always give more, so one of the two is wrong."
    ),
    "not_insured_at_full_retirement_age": (
        "The worker claims after full retirement age and wasn't fully insured yet "
        "at that age. Only insured months earn delayed credits "
        "(42 U.S.C. 402(w)(2)(B)(i)), and the calculator counts every month."
    ),
    "yearly_number_missing": (
        "A maximum of taxable pay, average wage, bend point or yearly increase that "
        "this row needs is missing."
    ),
    "before_claim": "The month asked for comes before the claim.",
    "uncovered_pension_not_known": (
        "The table doesn't say whether the worker gets a pension from uncovered "
        "work, and the row is for a month before January 2024."
    ),
    "uncovered_pension_before_2024": (
        "A pension from work that Social Security doesn't cover could reduce "
        "benefits for months before January 2024 (former 42 U.S.C. 415(a)(7), "
        "repealed by Pub. L. 118-273), and the calculator lacks that reduction."
    ),
}

WORKER_COLUMNS = (
    "worker_id",
    "birth_date",
    "claim_month",
    "insured",
    "insured_at_full_retirement_age",
    "disability_before_retirement",
    "uncovered_pension",
    "first_pay_year",
)
AMOUNT_COLUMNS = ("aime", "eligibility_pia", "cola_pia", "age_adjusted_benefit")
NO_AMOUNTS = (None,) * len(AMOUNT_COLUMNS)


@dataclass(frozen=True)
class YearlyNumbers:
    """The published or projected numbers behind the amounts, by calendar year.

    ``bend_points`` is keyed by the year of reaching 62. ``cola_events`` needs
    an entry for every year's December, also for a year without an increase.
    """

    wage_base: Mapping[int, Decimal | int | float | str]
    nawi: Mapping[int, Decimal | int | float | str]
    bend_points: Mapping[int, tuple]
    cola_events: tuple[ColaEvent, ...]


def yearly_numbers_at(parameters, through_year):
    """Read the numbers for benefits through December of ``through_year``.

    ``parameters`` is the callable parameter tree. Core repeats a parameter's
    last value forever, so a year after the last dated value is left out here
    and a row that needs it gets a reason. The yearly increases are the
    exception: this raises an error if the index behind them ends before the
    year after ``through_year``.
    """

    def by_year(parameter):
        last = max(
            int(entry.instant_str[:4])
            for entry in parameter.values_list
            if entry.value is not None
        )
        years = range(1951, min(last, through_year) + 1)
        return {year: parameter(f"{year}-01-01") for year in years}

    nawi = by_year(parameters.gov.ssa.nawi)
    # Bend points follow the average wage of two years before (415(a)(1)(B)).
    last_bend_year = min(through_year, max(nawi) + 2)
    return YearlyNumbers(
        wage_base=by_year(parameters.gov.ssa.social_security.wage_base),
        nawi=nawi,
        bend_points={
            year: bend_points_at(parameters, year)
            for year in range(EARLIEST_HISTORY_ELIGIBILITY_YEAR, last_bend_year + 1)
        },
        cola_events=read_parameter_events(parameters, through_year + 1),
    )


def benefits_for_workers(workers, pay, requests, numbers):
    """Price each requested worker and year, or say why the calculator can't.

    ``workers`` has one row for each worker:

    * ``worker_id``, ``birth_date`` and ``claim_month`` (YYYY-MM), the first
      month of the retirement benefit;
    * ``insured`` and ``insured_at_full_retirement_age``: whether the worker is
      fully insured in the month of the claim and at full retirement age. The
      second one is read only for a claim after full retirement age;
    * ``disability_before_retirement``: whether there was a disability benefit
      or a period of disability before the claim;
    * ``uncovered_pension``: whether the worker gets a pension from work that
      Social Security doesn't cover;
    * ``first_pay_year``: the worker's first year in the pay table. The caller
      states that there was no covered pay before it. It can be 1951 for
      everybody: zeros before the year of birth change nothing.

    Those four facts are True, False or missing.

    ``pay`` has ``worker_id``, ``year`` and ``pay``: a year's covered wages and
    self-employment income, not yet cut at the maximum. It needs a row for every
    year from ``first_pay_year`` through the year before the claim, zeros
    included. Later years may stay out only if they had no pay: pay from the
    year of the claim on gives a reason, and the call can't miss what isn't
    there.

    ``requests`` has ``worker_id``, ``year`` and, if wanted, ``month`` (1 to
    12). Without a month, the amounts are for January, or for the month of the
    claim in the year of the claim.

    The amounts leave out the special minimum (42 U.S.C. 415(a)(1)(C)(i)), and
    no reason says so: the calculator lacks the yearly pay thresholds behind it.
    A worker with many years of low pay can be due more.

    The result has one row for each request, in the same order and with the
    same index: average indexed monthly earnings, the basic amount in the year
    of reaching 62, that amount after the yearly increases, the amount at the
    claiming age to the dime, and the reason if there are no amounts. Amounts
    are exact decimals. A table that can't be read raises an error.
    """
    _check_tables(workers, pay, requests)
    pay_by_worker = _pay_by_worker(pay)
    history_parameters = HistoryParameters(numbers.wage_base, numbers.nawi)
    increases = {int(event.effective_month[:4]) for event in numbers.cola_events}
    months = requests["month"] if "month" in requests else [None] * len(requests)
    asked = {}
    for position, request in enumerate(
        zip(requests["worker_id"], requests["year"], months, strict=True)
    ):
        asked.setdefault(request[0], []).append((position, *request[1:]))
    rows = [None] * len(requests)
    for facts in workers[list(WORKER_COLUMNS)].itertuples(index=False):
        if facts.worker_id not in asked:
            continue
        try:
            career = _career(
                facts,
                pay_by_worker.get(facts.worker_id, {}),
                numbers,
                history_parameters,
            )
        except ValueError as error:
            raise ValueError(f"Worker {facts.worker_id}: {error}") from error
        for position, year, month in asked[facts.worker_id]:
            number = _month_asked_for(int(year), month, career.claim)
            amounts, reason = _row(career, number, numbers, increases)
            rows[position] = (
                facts.worker_id,
                number // 12,
                number % 12 + 1,
                *amounts,
                reason,
            )
    result = pd.DataFrame(
        rows,
        columns=["worker_id", "year", "month", *AMOUNT_COLUMNS, "reason"],
        index=requests.index,
        dtype=object,
    )
    return result.astype({"year": "int64", "month": "int64", "aime": "Int64"})


@dataclass(frozen=True)
class _Career:
    """What a worker's rows have in common: worked out once, or a reason."""

    birth: date
    claim: int
    eligibility_year: int
    uncovered_pension: bool | None
    reason: str | None = None
    aime: int | None = None
    pia: Decimal | None = None


def _career(facts, pay, numbers, history_parameters):
    birth = date.fromisoformat(str(facts.birth_date)[:10])
    claim = month_number(str(facts.claim_month)[:7])
    claim_year = claim // 12
    # An age is reached the day before the birthday (20 CFR 404.2(c)(4)).
    eligibility_year = attainment_month(birth, 744) // 12
    common = (birth, claim, eligibility_year, _fact(facts, "uncovered_pension"))

    def refused(reason):
        return _Career(*common, reason=reason)

    if eligibility_year < EARLIEST_HISTORY_ELIGIBILITY_YEAR:
        return refused("reached_62_before_1984")
    disability = _fact(facts, "disability_before_retirement")
    if disability is not False:
        known = disability is not None
        return refused(
            "disability_before_retirement" if known else "disability_not_known"
        )
    insured = _fact(facts, "insured")
    if insured is not True:
        return refused("insured_not_known" if insured is None else "not_insured")
    record = SuppliedRecord(
        source="aime",
        worker_id=str(facts.worker_id),
        birth_date=birth,
        entitlement_month=month_string(claim),
        insured=True,
        eligibility_year=eligibility_year,
    )
    # The record's own check knows the first possible month. Everything else that
    # it checks has been settled above.
    try:
        record.benchmark()
    except ValueError as error:
        if "precedes the first eligible month" not in str(error):
            raise
        return refused("claim_before_first_month")

    known_pay = {year: a for year, a in pay.items() if not math.isnan(a)}
    if any(year >= claim_year and a > 0 for year, a in known_pay.items()):
        return refused("pay_from_claim_year_on")
    if pd.isna(facts.first_pay_year):
        return refused("pay_missing")
    first_year = int(facts.first_pay_year)
    if min(pay, default=first_year) < first_year:
        raise ValueError("the pay table has a year before first_pay_year")
    first_year = min(first_year, claim_year - 1)
    needed = {*range(first_year, claim_year), *(y for y in pay if y >= claim_year)}
    if not needed <= known_pay.keys():
        return refused("pay_missing")
    if any(year < birth.year and a > 0 for year, a in known_pay.items()):
        raise ValueError("the pay table has pay before the year of birth")
    if any(year < 1951 and a > 0 for year, a in known_pay.items()):
        return refused("pay_before_1951")
    # The calculator's histories start in 1951 or, if later, the year of birth.
    years = range(max(first_year, 1951, birth.year), claim_year)
    if claim > attainment_month(birth, full_retirement_age_months(birth)):
        insured = _fact(facts, "insured_at_full_retirement_age")
        if insured is not True:
            return refused(
                "insured_not_known"
                if insured is None
                else "not_insured_at_full_retirement_age"
            )
    # Pay is indexed to the second year before 62 (42 U.S.C. 415(b)(3)).
    index_year = eligibility_year - 2
    wage_years = {index_year, *(year for year in years if year < index_year)}
    if (
        not set(years) <= numbers.wage_base.keys()
        or not wage_years <= numbers.nawi.keys()
        or eligibility_year not in numbers.bend_points
    ):
        return refused("yearly_number_missing")
    history = EarningsHistory(
        first_year=years.start,
        records=tuple(EarningsRecord(year, known_pay[year], 0) for year in years),
        certified_zero_before_first_year=True,
    )
    aime = compute_history(
        history, eligibility_year, claim_year, history_parameters, birth_year=birth.year
    ).aime
    if aime == 0:
        return refused("insured_but_average_pay_is_zero")
    pia = compute_pia(
        aime, eligibility_year, bend_points=numbers.bend_points[eligibility_year]
    )
    return _Career(*common, aime=aime, pia=pia)


def _row(career, number, numbers, increases):
    """The amounts for one month, or a reason."""
    if career.reason:
        return NO_AMOUNTS, career.reason
    if number < career.claim:
        return NO_AMOUNTS, "before_claim"
    if number < 2024 * 12 and career.uncovered_pension is not False:
        known = career.uncovered_pension is not None
        return NO_AMOUNTS, (
            "uncovered_pension_before_2024" if known else "uncovered_pension_not_known"
        )
    # December's benefit is the first with that December's increase.
    if not set(range(career.eligibility_year, (number + 1) // 12)) <= increases:
        return NO_AMOUNTS, "yearly_number_missing"
    # The steps and roundings of household.calculate_year, for one month.
    cola_pia = apply_colas(
        career.pia,
        career.eligibility_year,
        month_string(number + 1),
        numbers.cola_events,
    )
    factor = claiming_factor(
        career.birth, month_string(career.claim), month_string(number)
    )
    benefit = truncate_dime(rational(cola_pia) * factor)
    return (career.aime, career.pia, cola_pia, benefit), None


def _month_asked_for(year, month, claim):
    if month is None or pd.isna(month):
        return claim if year == claim // 12 else year * 12
    return year * 12 + int(month) - 1


def _fact(facts, name):
    """True, False or None. Anything else, such as the text "False", raises."""
    value = getattr(facts, name)
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if value is None or value is pd.NA or (isinstance(value, float) and value != value):
        return None
    raise ValueError(f"{name} must be True, False or missing")


def _pay_by_worker(pay):
    """Each worker's pay by year. A missing amount stays a NaN."""
    ordered = pay.sort_values(["worker_id", "year"], kind="stable")
    ids = ordered["worker_id"].to_numpy()
    years = ordered["year"].astype(int).tolist()
    amounts = ordered["pay"].astype(float).tolist()
    starts = np.flatnonzero(ids[1:] != ids[:-1]) + 1
    bounds = [0, *starts.tolist(), len(ids)] if len(ids) else []
    return {
        ids[start]: dict(zip(years[start:end], amounts[start:end], strict=True))
        for start, end in zip(bounds, bounds[1:])
    }


def _check_tables(workers, pay, requests):
    for name, table, columns in (
        ("workers", workers, WORKER_COLUMNS),
        ("pay", pay, ("worker_id", "year", "pay")),
        ("requests", requests, ("worker_id", "year")),
    ):
        missing = [column for column in columns if column not in table]
        if missing:
            raise ValueError(f"The {name} table lacks {', '.join(missing)}")
    known = set(workers["worker_id"])
    for name, table in (("pay", pay), ("requests", requests)):
        unknown = set(table["worker_id"]) - known
        if unknown:
            raise ValueError(
                f"Some workers in the {name} table aren't in the workers table, "
                f"such as {next(iter(unknown))}"
            )
    if workers["worker_id"].duplicated().any():
        raise ValueError("The workers table has more than one row for a worker")
    if pay.duplicated(["worker_id", "year"]).any():
        raise ValueError("The pay table has more than one row for a worker and year")
    amounts = pay["pay"].astype(float)
    if ((amounts < 0) | np.isinf(amounts)).any():
        raise ValueError("Pay must be zero or more, and finite")
    if "month" in requests and not requests["month"].dropna().between(1, 12).all():
        raise ValueError("A requested month must be 1 to 12")
