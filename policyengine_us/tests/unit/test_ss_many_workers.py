"""The calculator against Social Security's own program, and one call for many workers.

``ss_many_workers_ssa_amounts.json`` holds 300 invented workers with the amounts
that Social Security's own program gives them. Its first lines say how they
were made and chosen. Every amount has to agree to the cent. A worker whose
amounts differ carries the name of the difference, and then the rule of law
under that name has to give Social Security's amount to the cent.

No case here builds a model: the parameters come from the system that the
package has already loaded.
"""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from fractions import Fraction
from pathlib import Path

import pandas as pd
import pytest

from policyengine_us import Simulation
from policyengine_us.tools.social_security import many_workers
from policyengine_us.tools.social_security.history import (
    EarningsHistory,
    EarningsRecord,
    HistoryParameters,
)
from policyengine_us.tools.social_security.household import (
    SuppliedRecord,
    attainment_month,
    calculate_year,
    delayed_credit_rate,
    full_retirement_age_months,
    month_number,
    truncate_dime,
)
from policyengine_us.tools.social_security.many_workers import (
    REASONS,
    benefits_for_workers,
    yearly_numbers_at,
)

FILE = Path(__file__).with_name("ss_many_workers_ssa_amounts.json")
DATA = json.loads(FILE.read_text(encoding="utf-8"))
WORKERS = {worker["id"]: worker for worker in DATA["workers"]}
# One more worker, whose average pay depends on rounding each year to the cent.
CENT_WORKER = DATA["cent_worker"]["worker"]
AMOUNTS = ["aime", "eligibility_pia", "cola_pia", "age_adjusted_benefit"]


@pytest.fixture(scope="module")
def numbers():
    parameters = Simulation.default_tax_benefit_system_instance.parameters
    return yearly_numbers_at(parameters, 2025)


def expected(worker, month):
    """Social Security's four amounts for one worker and month."""
    increased, at_claiming_age = map(Decimal, worker["months"][month])
    basic = Decimal(worker["basic_amount"])
    return [worker["average_pay"], basic, increased, at_claiming_age]


def calculated(worker, month, numbers):
    """The household calculator's four amounts, from the whole pay history."""
    birth = date.fromisoformat(worker["birth"])
    eligibility = attainment_month(birth, 744) // 12
    record = SuppliedRecord(
        source="history",
        worker_id=worker["id"],
        birth_date=birth,
        entitlement_month=worker["claim"],
        insured=True,
        eligibility_year=eligibility,
        no_special_monthly_test=True,
        no_prior_withholding_adjustment=True,
        earnings_test_no_trigger=True,
        history=EarningsHistory(
            first_year=worker["first_pay_year"],
            records=tuple(
                EarningsRecord(year, pay, 0)
                for year, pay in enumerate(worker["pay"], worker["first_pay_year"])
            ),
            certified_zero_before_first_year=True,
        ),
        history_parameters=HistoryParameters(numbers.wage_base, numbers.nawi),
    )
    annual = calculate_year(
        record,
        int(month[:4]),
        bend_points=numbers.bend_points[eligibility],
        cola_events=numbers.cola_events,
    )
    row = next(row for row in annual.ledger if row.entitlement_month == month)
    benefit = truncate_dime(row.unrounded_benefit)
    return [annual.history.aime, row.eligibility_pia, row.cola_pia, benefit]


def special_minimum(years_of_coverage, through, valued, events):
    """42 U.S.C. 415(a)(1)(C)(i), with the increases first paid by ``through``.

    $11.50 for each year of coverage above 10 and up to 30, from January 1979.
    Each increase through June 1981 rounds up to a dime and later ones round
    down (POMS RS 00601.020). ``valued`` is the month of the check, which
    decides between 2.4 and 2.5 percent for December 1999.
    """
    amount = Decimal("11.50") * (min(years_of_coverage, 30) - 10)
    for event in sorted(events, key=lambda event: event.payment_month):
        if event.effective_month >= "1979" and event.payment_month <= through:
            up = event.effective_month < "1982"
            amount = (amount * (1 + event.rate_at_valuation(valued))).quantize(
                Decimal("0.1"), rounding=ROUND_CEILING if up else ROUND_FLOOR
            )
    return amount


def with_the_named_rule(worker, month, amounts, numbers):
    """What the calculator's amounts become with the rule under the worker's name."""
    aime, basic, increased, benefit = amounts
    birth = date.fromisoformat(worker["birth"])
    claim, number = month_number(worker["claim"]), month_number(month)
    retirement = attainment_month(birth, full_retirement_age_months(birth))
    if worker["difference"] == "special_minimum":
        years, events = worker["years_of_coverage"], numbers.cola_events
        year = attainment_month(birth, 744) // 12
        paid = f"{(number + 1) // 12}-{(number + 1) % 12 + 1:02d}"
        higher = special_minimum(years, paid, paid, events)
        at_62 = special_minimum(years, f"{year}-12", paid, events)
        if claim > retirement:
            # 42 U.S.C. 402(w)(1) and (5): no delayed credits on the minimum,
            # but never less than the wage formula's amount with its credits.
            benefit = max(benefit, higher)
        else:
            early = retirement - claim
            factor = (
                1 - Fraction(min(early, 36), 180) - Fraction(max(early - 36, 0), 240)
            )
            benefit = truncate_dime(Fraction(higher) * factor)
        return [aime, max(basic, at_62), max(increased, higher), benefit]
    # 42 U.S.C. 402(w)(2)(B)(i) and (3): only insured months count, through the
    # December before, or from the month of reaching 70 every month up to it.
    age_70 = attainment_month(birth, 840)
    end = min(claim, age_70)
    if number < age_70:
        end = min(end, number // 12 * 12)
    start = max(retirement, month_number(worker["fully_insured_from"]))
    factor = 1 + max(0, end - start) * delayed_credit_rate(birth) / 12
    return [aime, basic, increased, truncate_dime(Fraction(increased) * factor)]


def test_file_is_small_and_names_every_difference():
    assert len(WORKERS) == len(DATA["workers"]) == 300
    assert FILE.stat().st_size < 300_000
    used = {worker.get("difference") for worker in WORKERS.values()} - {None}
    assert used == set(DATA["differences"])
    for difference in DATA["differences"].values():
        assert difference["reason"] and "42 U.S.C." in difference["law"]


def test_calculator_gives_social_securitys_amounts_to_the_cent(numbers):
    wrong = []
    for worker in [*WORKERS.values(), CENT_WORKER]:
        differs = False
        for month in worker["months"]:
            amounts = calculated(worker, month, numbers)
            target = expected(worker, month)
            differs = differs or amounts != target
            if "difference" in worker:
                amounts = with_the_named_rule(worker, month, amounts, numbers)
            if amounts != target:
                wrong.append(f"{worker['id']} {month}: {amounts}, SSA {target}")
        # A name must go once the calculator no longer needs it.
        if differs != ("difference" in worker):
            wrong.append(f"{worker['id']}: differs is {differs}")
    assert not wrong, "\n".join(wrong)


def tables(workers):
    """The call's three tables for workers in the file, one request per month."""
    rows, pay, requests = [], [], []
    for worker in workers:
        birth = date.fromisoformat(worker["birth"])
        retirement = attainment_month(birth, full_retirement_age_months(birth))
        insured_from = worker.get("fully_insured_from", worker["birth"][:7])
        rows.append(
            {
                "worker_id": worker["id"],
                "birth_date": worker["birth"],
                "claim_month": worker["claim"],
                "insured": True,
                "insured_at_full_retirement_age": month_number(insured_from)
                <= retirement,
                "disability_before_retirement": False,
                "uncovered_pension": False,
                "first_pay_year": worker["first_pay_year"],
            }
        )
        pay += [
            {"worker_id": worker["id"], "year": year, "pay": amount}
            for year, amount in enumerate(worker["pay"], worker["first_pay_year"])
        ]
        requests += [
            {"worker_id": worker["id"], "year": int(month[:4]), "month": int(month[5:])}
            for month in worker["months"]
        ]
    return pd.DataFrame(rows), pd.DataFrame(pay), pd.DataFrame(requests)


@pytest.fixture(scope="module")
def many(numbers):
    return benefits_for_workers(*tables(WORKERS.values()), numbers)


def test_call_gives_social_securitys_amounts(many, numbers):
    wrong = []
    for row in many.itertuples():
        worker = WORKERS[row.worker_id]
        month = f"{row.year}-{row.month:02d}"
        amounts = [getattr(row, name) for name in AMOUNTS]
        if worker.get("difference") == "credits_before_insured":
            good = row.reason == "not_insured_at_full_retirement_age"
        else:
            if "difference" in worker:
                amounts = with_the_named_rule(worker, month, amounts, numbers)
            good = row.reason is None and amounts == expected(worker, month)
        if not good:
            wrong.append(f"{row}, SSA {expected(worker, month)}")
    assert not wrong, "\n".join(wrong)
    assert len(many) == sum(len(worker["months"]) for worker in WORKERS.values())


def test_rounding_to_the_cent_and_no_benefit_without_insurance(numbers):
    # The program prints this worker's amounts although no benefit is due.
    workers, pay, requests = tables([CENT_WORKER])
    result = benefits_for_workers(workers, pay, requests, numbers)
    for row, month in zip(result.itertuples(), CENT_WORKER["months"], strict=True):
        amounts = [getattr(row, name) for name in AMOUNTS]
        assert amounts == expected(CENT_WORKER, month)
    refused = benefits_for_workers(
        workers.assign(insured=False), pay, requests, numbers
    )
    assert refused["reason"].tolist() == ["not_insured"] * len(requests)
    assert refused[AMOUNTS].isna().all(axis=None)


def test_a_year_means_january_or_the_month_of_the_claim(numbers):
    worker = next(
        worker
        for worker in WORKERS.values()
        if "difference" not in worker
        and worker["claim"][5:] not in ("01", "12")
        and f"{int(worker['claim'][:4]) + 1}-01" in worker["months"]
    )
    workers, pay, _ = tables([worker])
    claim_year = int(worker["claim"][:4])
    years = pd.DataFrame(
        {"worker_id": worker["id"], "year": [claim_year + 1, claim_year]}
    )
    result = benefits_for_workers(workers, pay, years, numbers)
    assert result["month"].tolist() == [1, int(worker["claim"][5:])]
    for row, month in zip(
        result.itertuples(), (f"{claim_year + 1}-01", worker["claim"]), strict=True
    ):
        assert [getattr(row, name) for name in AMOUNTS] == expected(worker, month)


def test_order_and_company_change_nothing(many, numbers):
    workers, pay, requests = tables(WORKERS.values())
    shuffled = benefits_for_workers(
        workers.sample(frac=1, random_state=1),
        pay.sample(frac=1, random_state=2),
        requests.sample(frac=1, random_state=3),
        numbers,
    )
    pd.testing.assert_frame_equal(shuffled.sort_index(), many)
    for worker in list(WORKERS.values())[::25]:
        alone = benefits_for_workers(*tables([worker]), numbers)
        among = many[many["worker_id"] == worker["id"]].reset_index(drop=True)
        pd.testing.assert_frame_equal(alone, among)


def test_average_pay_is_worked_out_once_for_each_worker(numbers, monkeypatch):
    calls = []
    compute = many_workers.compute_history

    def counted(*args, **kwargs):
        calls.append(args)
        return compute(*args, **kwargs)

    monkeypatch.setattr(many_workers, "compute_history", counted)
    chosen = [w for w in WORKERS.values() if "difference" not in w][:5]
    workers, pay, _ = tables(chosen)
    requests = pd.DataFrame(
        [(w["id"], y) for y in range(2020, 2025) for w in chosen],
        columns=["worker_id", "year"],
    )
    result = benefits_for_workers(workers, pay, requests, numbers)
    assert result["reason"].isna().sum() == 25
    assert len(calls) == 5


# A worker born June 15, 1950 who reaches 62 in 2012 and full retirement age in
# June 2016, claims in September 2017 and earned $30,000 in every year from 1972.
CLAIM_YEAR = 2017
FACTS = {
    "worker_id": 7,
    "birth_date": "1950-06-15",
    "claim_month": "2017-09",
    "insured": True,
    "insured_at_full_retirement_age": True,
    "disability_before_retirement": False,
    "uncovered_pension": False,
    "first_pay_year": 1972,
}


def ask(numbers, facts=(), year=2020, pay_changes=(), **request):
    """The one row for the worker above after changing some facts or pay."""
    amounts = {y: 30_000 for y in range(1972, CLAIM_YEAR)} | dict(pay_changes)
    pay = pd.DataFrame(
        [(7, y, a) for y, a in amounts.items() if a != "no row"],
        columns=["worker_id", "year", "pay"],
    )
    workers = pd.DataFrame([FACTS | dict(facts)])
    requests = pd.DataFrame([{"worker_id": 7, "year": year} | request])
    (row,) = benefits_for_workers(workers, pay, requests, numbers).itertuples()
    if row.reason is None:
        assert all(getattr(row, name) > 0 for name in AMOUNTS)
    else:
        # A refused row shows no amount at all, not even a zero.
        assert all(pd.isna(getattr(row, name)) for name in AMOUNTS)
        assert row.reason in REASONS
    return row.reason


def without(mapping, *years):
    return {year: value for year, value in mapping.items() if year not in years}


REASON_CASES = {
    "reached_62_before_1984": dict(
        facts={"birth_date": "1921-06-15", "claim_month": "1990-01"}
    ),
    "insured_not_known": dict(facts={"insured": None}),
    "not_insured": dict(facts={"insured": False}),
    "disability_not_known": dict(facts={"disability_before_retirement": None}),
    "disability_before_retirement": dict(facts={"disability_before_retirement": True}),
    "claim_before_first_month": dict(facts={"claim_month": "2012-06"}),
    "pay_from_claim_year_on": dict(pay_changes={CLAIM_YEAR: 1}),
    "pay_missing": dict(pay_changes={1990: "no row"}),
    "pay_before_1951": dict(
        facts={"birth_date": "1932-06-15", "claim_month": "1995-01"}
        | {"first_pay_year": 1950},
        pay_changes={y: 3_000 if y < 1995 else "no row" for y in range(1950, 2017)},
        year=1996,
    ),
    "insured_but_average_pay_is_zero": dict(
        pay_changes={y: 0 for y in range(1972, CLAIM_YEAR)}
    ),
    "not_insured_at_full_retirement_age": dict(
        facts={"insured_at_full_retirement_age": False}
    ),
    "before_claim": dict(year=2016),
    "uncovered_pension_not_known": dict(facts={"uncovered_pension": None}),
    "uncovered_pension_before_2024": dict(facts={"uncovered_pension": True}),
    "yearly_number_missing": dict(year=2027),
}


def test_every_reason_has_a_case():
    assert set(REASON_CASES) == set(REASONS)


@pytest.mark.parametrize("reason", REASON_CASES)
def test_each_reason(reason, numbers):
    assert ask(numbers) is None
    assert ask(numbers, **REASON_CASES[reason]) == reason


def test_any_missing_number_refuses_only_the_rows_that_need_it(numbers):
    for changed in (
        replace(numbers, wage_base=without(numbers.wage_base, 1972)),
        replace(numbers, wage_base=without(numbers.wage_base, 2016)),
        replace(numbers, nawi=without(numbers.nawi, 2009)),
        replace(numbers, nawi=without(numbers.nawi, 2010)),
        replace(numbers, bend_points=without(numbers.bend_points, 2012)),
        replace(
            numbers,
            cola_events=[
                event
                for event in numbers.cola_events
                if event.effective_month != "2015-12"
            ],
        ),
    ):
        assert ask(changed) == "yearly_number_missing"
    # Pay after the second year before 62 isn't indexed, so 2011 isn't needed.
    assert ask(replace(numbers, nawi=without(numbers.nawi, 2011))) is None
    # December already has December's increase; November doesn't.
    until_2023 = replace(
        numbers,
        cola_events=[e for e in numbers.cola_events if e.payment_month < "2024"],
    )
    assert ask(until_2023, year=2023, month=11) is None
    assert ask(until_2023, year=2023, month=12) == "yearly_number_missing"


def test_edges_of_the_reasons(numbers):
    # Zero pay after the claim is no pay, and missing pay is not zero.
    assert ask(numbers, pay_changes={CLAIM_YEAR: 0, 2018: 0}) is None
    assert ask(numbers, pay_changes={2018: 1}) == "pay_from_claim_year_on"
    assert ask(numbers, pay_changes={1990: None}) == "pay_missing"
    assert ask(numbers, pay_changes={2018: None}) == "pay_missing"
    assert ask(numbers, pay_changes={1972: "no row"}) == "pay_missing"
    # $300 in a single year is pay, but its monthly average is still zero.
    little = {year: 0 for year in range(1972, 2016)} | {2016: 300}
    assert ask(numbers, pay_changes=little) == "insured_but_average_pay_is_zero"
    # A year before 1951 without pay does no harm.
    early = REASON_CASES["pay_before_1951"]
    no_early_pay = early["pay_changes"] | {1950: 0}
    assert ask(numbers, early["facts"], 1996, no_early_pay) is None
    # The offset for uncovered pensions ended with benefits for December 2023.
    pension = {"uncovered_pension": True}
    assert ask(numbers, pension, year=2023) == "uncovered_pension_before_2024"
    assert ask(numbers, pension, year=2024) is None
    # Insurance at full retirement age matters only for credits after it.
    not_yet = {"insured_at_full_retirement_age": False, "claim_month": "2016-06"}
    late_pay = {2016: "no row"}
    assert ask(numbers, not_yet, pay_changes=late_pay) is None
    unknown = {"insured_at_full_retirement_age": float("nan")}
    assert ask(numbers, unknown) == "insured_not_known"
    # The first possible month is the first one spent entirely at 62.
    pay_from_2012 = {year: "no row" for year in range(2012, CLAIM_YEAR)}
    first = {"claim_month": "2012-07"}
    assert ask(numbers, first, pay_changes=pay_from_2012) is None
    # A row before the claim, in the year of the claim.
    assert ask(numbers, year=CLAIM_YEAR, month=8) == "before_claim"
    assert ask(numbers, year=CLAIM_YEAR, month=9) is None


def test_cents_of_pay_count(numbers):
    # Every worker in the file has whole dollars of pay. $30,300 in every year
    # averages $4,943 a month, and $30,300.90 averages $4,944.
    pay = pd.DataFrame({"year": range(1972, CLAIM_YEAR), "worker_id": 7})
    request = pd.DataFrame([{"worker_id": 7, "year": 2020}])
    for amount, average in ((30_300, 4_943), (30_300.90, 4_944)):
        result = benefits_for_workers(
            pd.DataFrame([FACTS]), pay.assign(pay=amount), request, numbers
        )
        assert result["aime"].tolist() == [average]


def test_zero_pay_before_birth_changes_nothing(numbers):
    # One pay table can start in 1951 for everybody, also for later births.
    chosen = [w for w in WORKERS.values() if w["birth"] > "1953"][:5]
    workers, pay, requests = tables(chosen)
    usual = benefits_for_workers(workers, pay, requests, numbers)
    assert usual["reason"].isna().all()
    zeros = pd.DataFrame(
        [(w["id"], y, 0) for w in chosen for y in range(1951, w["first_pay_year"])],
        columns=["worker_id", "year", "pay"],
    )
    workers = workers.assign(first_pay_year=1951)
    padded = benefits_for_workers(workers, pd.concat([zeros, pay]), requests, numbers)
    pd.testing.assert_frame_equal(padded, usual)
    with pytest.raises(ValueError, match="before the year of birth"):
        some = pd.concat([zeros.assign(pay=1), pay])
        benefits_for_workers(workers, some, requests, numbers)


def test_unusable_tables_raise(numbers):
    two = list(WORKERS.values())[:2]
    workers, pay, requests = tables(two)
    later_start = workers.assign(first_pay_year=workers["first_pay_year"] + 1)
    for tables_and_message in (
        ((workers.drop(columns="insured"), pay, requests), "insured"),
        ((pd.concat([workers, workers]), pay, requests), "more than one row"),
        ((workers, pd.concat([pay, pay[:1]]), requests), "more than one row"),
        ((workers[:1], pay, requests[:1]), "aren't in the workers table"),
        ((workers[:1], pay[:1], requests), "aren't in the workers table"),
        ((workers, pay.assign(pay=-1.0), requests), "zero or more"),
        ((workers, pay.assign(pay=float("inf")), requests), "zero or more"),
        ((workers.assign(insured="False"), pay, requests), "True, False or missing"),
        ((workers.assign(birth_date=None), pay, requests), two[0]["id"]),
        ((later_start, pay, requests), "before first_pay_year"),
        ((workers, pay, requests.assign(month=13)), "1 to 12"),
    ):
        frames, message = tables_and_message
        with pytest.raises(ValueError, match=message):
            benefits_for_workers(*frames, numbers)


def test_yearly_numbers_stop_at_the_last_dated_value(numbers):
    # The parameter tree repeats a last value forever. The call must not.
    parameters = Simulation.default_tax_benefit_system_instance.parameters
    assert max(numbers.wage_base) == 2025
    assert numbers.wage_base[1960] == 4800
    assert numbers.nawi[2010] == pytest.approx(41673.83)
    assert numbers.bend_points[2012] == (767, 4624)
    entries = parameters.gov.ssa.nawi.values_list
    last = max(int(entry.instant_str[:4]) for entry in entries)
    assert max(yearly_numbers_at(parameters, 2030).nawi) == min(last, 2030)
