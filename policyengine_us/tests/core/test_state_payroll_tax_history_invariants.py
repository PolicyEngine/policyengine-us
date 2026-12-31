"""Invariants for the 2015-2027 histories of state employee payroll taxes.

The tables below copy the rates and wage bases that state agencies published,
from the sources cited in each parameter file, so these tests compare the
model with those publications and not with its own parameters.

Two tests read the stored parameters without a simulation:

1. Schedule: in every month from 2015 through each table's last year, every
   parameter this history covers equals the published value for that month.
   Rates for programs that began after 2015 read zero before their first contribution
   date: Connecticut Paid Leave (January 2021), Massachusetts PFML (October
   2019), New York Paid Family Leave (January 2018), the Oregon statewide
   transit tax (July 2018) and the Vermont Child Care Contribution (July 2024).
   New Jersey's TDI and FLI and Rhode Island's TDI use each year's rates
   and wage bases from 2015. The New York weekly wage cap applies only in 2018.
2. Dates: the stored Massachusetts changes occur at quarter starts. Annual
   rates read every month, including for off-quarter reforms.
   Vermont reads all twelve months for both child care contribution rates
   and the covered wage fraction, so rates can change in any month.

Hypothesis draws batches of workers, each with wages, a raise, a state, an
employer headcount and a share of the permitted employee premium that the
employer deducts (`employer_state_payroll_premium_deduction_share`, left at its
default of 1 for some workers and drawn outside 0 to 1 for others); a seeded
population of 100 workers adds breadth. Each batch runs as one vectorized
simulation covering SIMULATED_YEARS, which include each program's partial
first year (Oregon 2018, Massachusetts 2019, Vermont 2024). For every worker
and year:

3. Differential: each contribution equals the published rate, averaged over
   all twelve months where a rate starts mid-year, times the published
   taxable wages, with New York's weekly cap in 2018 and annual maximum
   thereafter. Where the law caps the
   employer's deduction and leaves the amount to the employer (Massachusetts
   PFML, New York PFL and the Vermont Child Care Contribution), the worker
   pays the deducted share, held between 0 and 1, of that permitted amount,
   and the Massachusetts and Vermont employer pays the rest on top of its own
   share.
4. Bounds: each contribution lies between zero and its highest monthly rate
   (for an employer contribution, plus the highest employee rate it may
   cover) times positive simulated employment wages. Nonpositive employment
   wages in the simulated batches yield zero contributions.
5. Monotonicity: no contribution falls when wages rise.
6. Agreement: the employer-total path equals the worker path for
   Massachusetts and Vermont when its covered taxable wages equal the worker's.
7. Geography: outside its state, each contribution is zero.
"""

import numpy as np
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

import pytest
from policyengine_core.reforms import set_parameter

from policyengine_us import Simulation
from policyengine_us.system import system

TOLERANCE = 0.01  # dollars
RATE_TOLERANCE = 1e-12
FIRST_YEAR = 2015  # policyengine_us.tools.parameters.FIRST_MODELED_YEAR
MONTHS = range(1, 13)

# Connecticut Paid Leave: 0.5% of wages up to the Social Security wage base
# from January 1, 2021 (CGS 31-49g(b)(1)).
CT_RATE, CT_START = 0.005, (2021, 1)

# Massachusetts PFML, Department of Family and Medical Leave: the family and
# medical leave rates from each month. Contributions began October 1, 2019.
# Through 2026 the employer may withhold all of the family rate and 40% of the
# medical rate; an employer with 25 or more covered individuals pays the other
# 60% of the medical rate.
MA_SCHEDULE = (
    ((2019, 10), 0.0013, 0.0062),
    ((2022, 1), 0.0012, 0.0056),
    ((2023, 1), 0.0011, 0.0052),
    ((2024, 1), 0.0018, 0.0070),
    ((2027, 1), 0.0070, 0.0018),
)
MA_FAMILY_EMPLOYEE_SHARE = 1
MA_MEDICAL_EMPLOYEE_SHARE = 0.4
MA_EMPLOYER_THRESHOLD = 25
MA_LAST_YEAR = 2027
MA_2027_EMPLOYEE_SHARES = (0.4, 1)

# New Jersey Department of Labor and Workforce Development, employer rate
# information: worker TDI rate, worker FLI rate, TDI and FLI worker wage base.
NJ_WORKER = {
    2015: (0.0025, 0.0009, 32_000),
    2016: (0.002, 0.0008, 32_600),
    2017: (0.0024, 0.001, 33_500),
    2018: (0.0019, 0.0009, 33_700),
    2019: (0.0017, 0.0008, 34_400),
    2020: (0.0026, 0.0016, 134_900),
    2021: (0.0047, 0.0028, 138_200),
    2022: (0.0014, 0.0014, 151_900),
    2023: (0, 0.0006, 156_800),
    2024: (0, 0.0009, 161_400),
    2025: (0.0023, 0.0033, 165_400),
    2026: (0.0019, 0.0023, 171_100),
    2027: (0.0024, 0.0024, 177_100),
}

# New York Paid Family Leave, Department of Financial Services rate decisions:
# employee rate and annual maximum contribution. The 2018 annual value
# applies to the state payroll groups covered by OSC Bulletin 1619.
NY_2018_WEEKLY_WAGE_CAP = 1_305.92
NY_PFL = {
    2018: (0.00126, 85.56),
    2019: (0.00153, 107.97),
    2020: (0.0027, 196.72),
    2021: (0.00511, 385.34),
    2022: (0.00511, 423.71),
    2023: (0.00455, 399.43),
    2024: (0.00373, 333.25),
    2025: (0.00388, 354.53),
    2026: (0.00432, 411.91),
    2027: (0.00452, 451.81),
}

# Oregon statewide transit tax: 0.1% of wages from July 1, 2018 (ORS 320.550;
# Oregon Department of Revenue).
OR_TRANSIT_RATE, OR_TRANSIT_START = 0.001, (2018, 7)

# Rhode Island TDI, Division of Taxation advisories and Department of Labor and
# Training quick references: employee rate and taxable wage base.
RI_TDI = {
    2015: (0.012, 64_200),
    2016: (0.012, 66_300),
    2017: (0.012, 68_100),
    2018: (0.011, 69_300),
    2019: (0.011, 71_000),
    2020: (0.013, 72_300),
    2021: (0.013, 74_000),
    2022: (0.011, 81_500),
    2023: (0.011, 84_000),
    2024: (0.012, 87_000),
    2025: (0.013, 89_200),
    2026: (0.011, 100_000),
}

# Vermont Child Care Contribution, Department of Taxes: 0.44% of wages from
# July 1, 2024, of which the employer may withhold 0.11% from the employee.
VT_EMPLOYEE_RATE, VT_EMPLOYER_RATE, VT_START = 0.0011, 0.0033, (2024, 7)

LAST_YEAR = 2026  # last year of the CT, OR and VT checks

# Social Security contribution and benefit base, Social Security Administration.
SS_WAGE_BASE = {2018: 128_400, 2019: 132_900, 2024: 168_600}

SIMULATED_YEARS = (2018, 2019, 2024)
STATES = ["CT", "MA", "NJ", "NY", "OR", "RI", "VT", "NH"]

P = system.parameters.gov.states


def _ma_rates(year_month):
    family = medical = 0
    for start, family_rate, medical_rate in MA_SCHEDULE:
        if year_month >= start:
            family, medical = family_rate, medical_rate
    return family, medical


def _from(start, year_month, rate):
    return rate if year_month >= start else 0


def _monthly(year, rate_in_month):
    return [rate_in_month((year, month)) for month in MONTHS]


def _published_monthly_rates(year):
    """Rates in force in each month of the year, by contribution variable."""
    ma = [_ma_rates((year, month)) for month in MONTHS]
    tdi, fli, _ = NJ_WORKER[year]
    ny_rate, _ = NY_PFL.get(year, (0, 0))
    ri_rate, _ = RI_TDI[year]
    return {
        "ct_employee_paid_leave_contribution": _monthly(
            year, lambda ym: _from(CT_START, ym, CT_RATE)
        ),
        "ma_employee_paid_leave_contribution": [
            MA_FAMILY_EMPLOYEE_SHARE * family + MA_MEDICAL_EMPLOYEE_SHARE * medical
            for family, medical in ma
        ],
        "ma_employer_paid_leave_contribution": [
            (1 - MA_FAMILY_EMPLOYEE_SHARE) * family
            + (1 - MA_MEDICAL_EMPLOYEE_SHARE) * medical
            for family, medical in ma
        ],
        "nj_employee_temporary_disability_insurance_contribution": [tdi] * 12,
        "nj_employee_family_leave_insurance_contribution": [fli] * 12,
        "ny_employee_paid_family_leave_contribution": [ny_rate] * 12,
        "or_employee_statewide_transit_tax": _monthly(
            year, lambda ym: _from(OR_TRANSIT_START, ym, OR_TRANSIT_RATE)
        ),
        "ri_employee_temporary_disability_insurance_contribution": [ri_rate] * 12,
        "vt_employee_child_care_contribution": _monthly(
            year, lambda ym: _from(VT_START, ym, VT_EMPLOYEE_RATE)
        ),
        "vt_employer_child_care_contribution": _monthly(
            year, lambda ym: _from(VT_START, ym, VT_EMPLOYER_RATE)
        ),
    }


STATE_OF = {
    "ct_employee_paid_leave_contribution": "CT",
    "ma_employee_paid_leave_contribution": "MA",
    "ma_employer_paid_leave_contribution": "MA",
    "nj_employee_temporary_disability_insurance_contribution": "NJ",
    "nj_employee_family_leave_insurance_contribution": "NJ",
    "ny_employee_paid_family_leave_contribution": "NY",
    "or_employee_statewide_transit_tax": "OR",
    "ri_employee_temporary_disability_insurance_contribution": "RI",
    "vt_employee_child_care_contribution": "VT",
    "vt_employer_child_care_contribution": "VT",
}


# Contributions the employer may deduct in part, and the employer contribution
# that pays the part it does not deduct (none is modeled for New York PFL).
DEDUCTED_IN_PART = (
    "ma_employee_paid_leave_contribution",
    "ny_employee_paid_family_leave_contribution",
    "vt_employee_child_care_contribution",
)
COVERS_UNDEDUCTED = {
    "ma_employer_paid_leave_contribution": "ma_employee_paid_leave_contribution",
    "vt_employer_child_care_contribution": "vt_employee_child_care_contribution",
}


def _expected(variable, year, wages, headcount, share):
    """The published amount, split by the share the employer deducts."""
    amount = _permitted(variable, year, wages, headcount)
    if variable in DEDUCTED_IN_PART:
        return share * amount
    if variable in COVERS_UNDEDUCTED:
        employee = COVERS_UNDEDUCTED[variable]
        return amount + (1 - share) * _permitted(employee, year, wages, headcount)
    return amount


def _permitted(variable, year, wages, headcount):
    """Published rate times published taxable wages, for workers in the state."""
    positive = np.maximum(wages, 0)
    rate = np.mean(_published_monthly_rates(year)[variable])
    if variable.startswith("ma_"):
        # Only evenly allocated Q4 wages are subject to the 2019 cap.
        fraction = 0.25 if year == 2019 else 1
        taxable = np.minimum(positive * fraction, SS_WAGE_BASE[year])
        rate /= fraction
    elif variable.startswith("ct_"):
        taxable = np.minimum(positive, SS_WAGE_BASE[year])
    elif variable.startswith("nj_"):
        taxable = np.minimum(positive, NJ_WORKER[year][2])
    elif variable.startswith("ri_"):
        taxable = np.minimum(positive, RI_TDI[year][1])
    else:
        taxable = positive
    amount = rate * taxable
    if variable == "ma_employer_paid_leave_contribution":
        amount = np.where(headcount >= MA_EMPLOYER_THRESHOLD, amount, 0)
    if variable.startswith("ny_"):
        if year == 2018:
            # The synthetic workers have no reported weeks worked.
            amount = rate * np.minimum(positive, 52 * NY_2018_WEEKLY_WAGE_CAP)
        else:
            amount = np.minimum(amount, NY_PFL.get(year, (0, 0))[1])
    return amount


def _instants(last_year):
    for year in range(FIRST_YEAR, last_year + 1):
        for month in MONTHS:
            yield year, month, f"{year}-{month:02d}-01"


def test_stored_histories_match_published_tables_in_every_month():
    ma = P.ma.tax.payroll.paid_leave
    nj = P.nj.tax.payroll
    ny = P.ny.tax.payroll.paid_family_leave
    oregon = getattr(P, "or").tax.payroll.statewide_transit
    ri = P.ri.tax.payroll.temporary_disability_insurance
    vt = P.vt.tax.payroll.child_care
    for year, month, instant in _instants(LAST_YEAR):
        year_month = (year, month)
        ct_rate = _from(CT_START, year_month, CT_RATE)
        assert P.ct.tax.payroll.paid_leave.employee_rate(instant) == ct_rate
        assert oregon.employee_rate(instant) == _from(
            OR_TRANSIT_START, year_month, OR_TRANSIT_RATE
        )
        assert vt.employee_rate(instant) == _from(
            VT_START, year_month, VT_EMPLOYEE_RATE
        )
        assert vt.employer_rate(instant) == _from(
            VT_START, year_month, VT_EMPLOYER_RATE
        )
        ri_rate, ri_base = RI_TDI[year]
        assert ri.employee_rate(instant) == ri_rate
        assert ri.taxable_wage_base(instant) == ri_base
    for year, month, instant in _instants(MA_LAST_YEAR):
        family, medical = _ma_rates((year, month))
        assert ma.family_rate(instant) == family
        assert ma.medical_rate(instant) == medical
        if (year, month) >= MA_SCHEDULE[0][0]:
            family_share, medical_share = (
                MA_2027_EMPLOYEE_SHARES
                if year == 2027
                else (MA_FAMILY_EMPLOYEE_SHARE, MA_MEDICAL_EMPLOYEE_SHARE)
            )
            assert ma.family_employee_share(instant) == family_share
            assert ma.medical_employee_share(instant) == medical_share
            assert ma.employer_headcount_threshold(instant) == MA_EMPLOYER_THRESHOLD
    for year, month, instant in _instants(2027):
        tdi, fli, base = NJ_WORKER[year]
        assert nj.temporary_disability_insurance.employee_rate(instant) == tdi
        assert nj.family_leave_insurance.employee_rate(instant) == fli
        assert nj.temporary_disability_insurance.taxable_wage_base(instant) == base
        ny_rate, ny_cap = NY_PFL.get(year, (0, 0))
        assert ny.employee_rate(instant) == ny_rate
        assert ny.annual_max_contribution(instant) == ny_cap
        if year == 2018:
            assert ny.weekly_wage_cap(instant) == NY_2018_WEEKLY_WAGE_CAP
        else:
            assert ny.weekly_wage_cap(instant) is None


def test_quarter_averaged_parameters_change_only_at_quarter_starts():
    # Check the published dates. Reforms can change terms in any month.
    ma = P.ma.tax.payroll.paid_leave
    averaged = [
        ma.family_rate,
        ma.medical_rate,
        ma.family_employee_share,
        ma.medical_employee_share,
        ma.employer_headcount_threshold,
    ]
    for parameter in averaged:
        for entry in parameter.values_list:
            _, month, day = entry.instant_str.split("-")
            assert int(month) in (1, 4, 7, 10) and day == "01", (
                parameter.name,
                entry.instant_str,
            )


wages = st.one_of(
    st.integers(-50_000, 0).map(float),
    st.integers(0, 400_000).map(float),
)
# None leaves the deduction share at its default of 1.
shares = st.one_of(
    st.none(),
    st.sampled_from([0.0, 0.25, 0.5, 1.0, -0.5, 1.5]),
    st.floats(-0.5, 1.5, allow_nan=False),
)
workers = st.fixed_dictionaries(
    {
        "wages": wages,
        "raise": st.integers(0, 100_000).map(float),
        "state": st.sampled_from(STATES),
        "headcount": st.integers(0, 60),
        "share": shares,
    }
)

SEED = 20261107


def _seeded_workers(n=100):
    rng = np.random.default_rng(SEED)
    return [
        {
            "wages": float(rng.integers(-50_000, 400_001)),
            "raise": float(rng.integers(0, 100_001)),
            "state": str(rng.choice(STATES)),
            "headcount": int(rng.integers(0, 61)),
            "share": None if rng.random() < 0.25 else float(rng.uniform(-0.5, 1.5)),
        }
        for _ in range(n)
    ]


def _people(batch):
    # Each worker appears twice, at their wages and after their raise.
    return [
        {**worker, "wages": wages, "twin": i}
        for i, worker in enumerate(batch)
        for wages in (worker["wages"], worker["wages"] + worker["raise"])
    ]


def _situation(people):
    def every_year(value):
        return {year: value for year in SIMULATED_YEARS}

    situation = {"people": {}, "households": {}}
    for i, person in enumerate(people):
        positive = max(person["wages"], 0)
        situation["people"][f"person_{i}"] = {
            "employment_income": every_year(person["wages"]),
            "employer_headcount": every_year(person["headcount"]),
            "employer_total_ma_paid_leave_taxable_wages": {
                year: min(positive * (0.25 if year == 2019 else 1), SS_WAGE_BASE[year])
                for year in SIMULATED_YEARS
            },
            "employer_total_vt_child_care_contribution_wages": {
                year: positive * (0.5 if year == 2024 else 1)
                for year in SIMULATED_YEARS
            },
        }
        if person["share"] is not None:
            situation["people"][f"person_{i}"][
                "employer_state_payroll_premium_deduction_share"
            ] = every_year(person["share"])
        situation["households"][f"household_{i}"] = {
            "members": [f"person_{i}"],
            "state_code": every_year(person["state"]),
        }
    return situation


def _check(batch):
    people = _people(batch)
    wages = np.array([person["wages"] for person in people])
    headcount = np.array([person["headcount"] for person in people])
    state = np.array([person["state"] for person in people])
    share = np.clip(
        [1.0 if person["share"] is None else person["share"] for person in people],
        0,
        1,
    )
    positive = np.maximum(wages, 0)
    base, raised = np.arange(0, len(people), 2), np.arange(1, len(people), 2)

    sim = Simulation(situation=_situation(people))
    for year in SIMULATED_YEARS:
        monthly = _published_monthly_rates(year)
        computed = {
            variable: np.asarray(sim.calculate(variable, year), dtype=float)
            for variable in STATE_OF
        }
        for variable, amount in computed.items():
            in_state = state == STATE_OF[variable]

            # 3. Differential against the published tables.
            expected = _expected(variable, year, wages, headcount, share)
            np.testing.assert_allclose(
                amount[in_state],
                expected[in_state],
                atol=TOLERANCE,
                rtol=0,
                err_msg=f"{variable} {year}",
            )

            # 4. Bounds.
            top_rate = max(monthly[variable])
            if variable in COVERS_UNDEDUCTED:
                top_rate += max(monthly[COVERS_UNDEDUCTED[variable]])
            assert (amount >= 0).all(), (variable, year)
            assert (amount <= top_rate * positive + TOLERANCE).all(), (variable, year)
            np.testing.assert_array_equal(amount[wages <= 0], 0)

            # 5. Monotonicity.
            assert (amount[raised] >= amount[base] - TOLERANCE).all(), (variable, year)

            # 7. Geography.
            np.testing.assert_array_equal(amount[~in_state], 0)

        # 6. Agreement of the employer-total and worker paths.
        employer_total = np.asarray(
            sim.calculate("employer_total_additional_state_payroll_tax", year),
            dtype=float,
        )
        for state_code, variable in (
            ("MA", "ma_employer_paid_leave_contribution"),
            ("VT", "vt_employer_child_care_contribution"),
        ):
            in_state = state == state_code
            np.testing.assert_allclose(
                employer_total[in_state],
                computed[variable][in_state],
                atol=TOLERANCE,
                rtol=0,
                err_msg=f"{variable} {year}",
            )


@settings(
    max_examples=4,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
@given(st.lists(workers, min_size=1, max_size=12))
def test_state_payroll_tax_history_invariants(batch):
    _check(batch)


def test_state_payroll_tax_history_invariants_seeded_population():
    _check(_seeded_workers())


@pytest.mark.parametrize(
    ("repeal_month", "months_taxed", "expected"),
    [("2018-10", 3, 2.50), ("2018-09", 2, 5 / 3)],
)
def test_oregon_2018_transit_tax_honors_monthly_rate_repeal(
    repeal_month, months_taxed, expected
):
    reform = set_parameter(
        "gov.states.or.tax.payroll.statewide_transit.employee_rate",
        0,
        start=repeal_month,
    )
    situation = {
        "people": {"worker": {"employment_income": {2018: 10_000}}},
        "households": {"or": {"members": ["worker"], "state_code": {2018: "OR"}}},
    }
    simulation = Simulation(situation=situation, reform=reform)
    # 0.1% applies for the months from July through the month before repeal.
    rate = simulation.calculate("or_employee_statewide_transit_tax_rate", 2018)
    assert rate[0] == pytest.approx(0.001 * months_taxed / 12)
    tax = simulation.calculate("or_employee_statewide_transit_tax", 2018)
    assert tax[0] == pytest.approx(expected)


def test_public_first_year_payroll_wages_with_omitted_inputs():
    cases = (
        ("MA", 2019, 160_000, "ma_paid_leave_2019_q4_wages", 40_000),
        ("NY", 2018, 52_000, "ny_paid_family_leave_weekly_capped_wages", 33_953.92),
        ("OR", 2018, 10_000, "or_statewide_transit_taxable_wages", 5_000),
        ("VT", 2024, 10_000, "vt_child_care_contribution_wages", 5_000),
    )
    people = {
        state: {"employment_income": {year: wages}}
        for state, year, wages, _, _ in cases
    }
    people["NY"]["weeks_worked"] = {2018: 26}
    simulation = Simulation(
        situation={
            "people": people,
            "households": {
                state: {"members": [state], "state_code": {year: state}}
                for state, year, _, _, _ in cases
            },
        }
    )
    actual = {
        variable: simulation.calculate(variable, year)[index]
        for index, (_, year, _, variable, _) in enumerate(cases)
    }
    assert actual == pytest.approx(
        {variable: expected for _, _, _, variable, expected in cases}
    )


@pytest.mark.parametrize(
    ("stop", "months", "employee", "employer"),
    [
        (None, 6, 26.40, 79.20),
        ("2024-08", 1, 4.40, 13.20),
        ("2024-09", 2, 8.80, 26.40),
    ],
)
def test_vermont_child_care_monthly_coverage(stop, months, employee, employer):
    # Hypothetical repeal of both rates, effective on the first of the month.
    reform = None
    if stop:
        reform = tuple(
            set_parameter(
                f"gov.states.vt.tax.payroll.child_care.{side}_rate", 0, start=stop
            )
            for side in ("employee", "employer")
        )
    people = {
        name: {
            "employment_income": {2023: 48_000, 2024: 48_000},
            "employer_total_payroll_tax_gross_wages": {2024: 96_000},
        }
        for name in ("even", "zero", "uneven")
    }
    for name, wages in (("zero", 0), ("uneven", 4_000)):
        people[name]["vt_child_care_contribution_wages"] = {2024: wages}
    simulation = Simulation(
        situation={
            "people": people,
            "households": {
                name: {"members": [name], "state_code": {2023: "VT", 2024: "VT"}}
                for name in people
            },
        },
        reform=reform,
    )
    # At full deduction each covered month adds $4,000 × 0.11% and $4,000 × 0.33%.
    for side, rate, amount, reported in (
        ("employee", VT_EMPLOYEE_RATE, employee, 4.40),
        ("employer", VT_EMPLOYER_RATE, employer, 13.20),
    ):
        variable = f"vt_{side}_child_care_contribution"
        assert simulation.calculate(f"{variable}_rate", 2024)[0] == pytest.approx(
            rate * months / 12
        )
        np.testing.assert_allclose(
            simulation.calculate(variable, 2024), [amount, 0, reported], atol=TOLERANCE
        )
        if stop is None:
            np.testing.assert_array_equal(simulation.calculate(variable, 2023), 0)
    np.testing.assert_allclose(
        simulation.calculate("employer_vt_child_care_covered_wages", 2024),
        8_000 * months,
        atol=TOLERANCE,
    )


def _ma_simulation(year, records, reform=None):
    people = {}
    households = {}
    for i, record in enumerate(records):
        name = f"worker_{i}"
        inputs = {
            "employer_headcount": 25,
            "employer_state_payroll_premium_deduction_share": 1,
            **record,
        }
        people[name] = {key: {year: value} for key, value in inputs.items()}
        households[name] = {"members": [name], "state_code": {year: "MA"}}
    return Simulation(
        situation={"people": people, "households": households}, reform=reform
    )


def test_ma_town_employees_have_independent_coverage():
    town = dict(
        age=40, employment_income=60_000, employer_ma_paid_leave_covered_workers=25
    )
    sim = _ma_simulation(
        2022,
        [
            dict(
                town,
                ma_paid_leave_excluded=True,
                employer_total_ma_paid_leave_taxable_wages=60_000,
            ),
            dict(town, ma_paid_leave_excluded=False),
            town,
        ],
    )
    # Full deductions: 0.12% family plus 40% of 0.56% medical.
    assert sim.calculate("ma_paid_leave_taxable_wages", 2022) == pytest.approx(
        [0, 60_000, 60_000]
    )
    assert sim.calculate("ma_employee_paid_leave_contribution", 2022) == pytest.approx(
        [0, 206.40, 206.40]
    )
    assert sim.calculate("ma_employer_paid_leave_contribution", 2022) == pytest.approx(
        [0, 201.60, 201.60]
    )
    assert sim.calculate("employer_total_additional_state_payroll_tax", 2022)[
        0
    ] == pytest.approx(201.60)


def test_ma_covered_count_controls_only_mandatory_employer_share():
    payroll = dict(
        employment_income=48_000, employer_total_ma_paid_leave_taxable_wages=300_000
    )
    records = [
        dict(payroll, employer_ma_paid_leave_covered_workers=n)
        for n in (0, 24, 25, 26, -1)
    ]
    records.extend(
        [
            payroll,
            dict(
                payroll,
                employer_ma_paid_leave_covered_workers=24,
                employer_state_payroll_premium_deduction_share=0,
            ),
        ]
    )
    sim = _ma_simulation(2019, records)
    # 60% of 0.62% on $300,000 or $12,000. The final employer
    # pays the permitted 0.378% worker share voluntarily.
    assert sim.calculate(
        "employer_total_additional_state_payroll_tax", 2019
    ) == pytest.approx([0, 0, 1116, 1116, 1116, 1116, 1134])
    assert sim.calculate("ma_employer_paid_leave_contribution", 2019) == pytest.approx(
        [0, 0, 44.64, 44.64, 44.64, 44.64, 45.36]
    )


@pytest.mark.parametrize(
    ("year", "stop", "covered", "employee", "employer"),
    [
        (2018, None, None, 0, 0),
        (2019, "2019-11", 4_000, 15.12, 14.88),
        (2019, None, 12_000, 45.36, 44.64),
        (2026, "2026-07", 30_000, 138, 126),
        (2026, "2026-10", 45_000, 207, 189),
        (2026, None, 60_000, 276, 252),
    ],
)
def test_ma_active_months(year, stop, covered, employee, employer):
    reform = None
    if stop:
        reform = tuple(
            set_parameter(f"gov.states.ma.tax.payroll.paid_leave.{rate}", 0, start=stop)
            for rate in ("family_rate", "medical_rate")
        )
    worker = dict(
        age=35,
        employment_income=60_000 if year == 2026 else 48_000,
        employer_ma_paid_leave_covered_workers=25,
    )
    records = [worker]
    if year == 2019:
        records.append(dict(worker, ma_paid_leave_2019_q4_wages=0))
    sim = _ma_simulation(year, records, reform)
    if covered is not None:
        assert sim.calculate("ma_paid_leave_taxable_wages", year)[0] == pytest.approx(
            covered
        )
    for side, expected in (("employee", employee), ("employer", employer)):
        amounts = sim.calculate(f"ma_{side}_paid_leave_contribution", year)
        assert amounts[0] == pytest.approx(expected)
        if year == 2019:
            assert amounts[1] == 0


@pytest.mark.parametrize("container", [list, tuple])
@pytest.mark.parametrize(
    "state, year, axis_name, maximum, reported, tax, expected",
    [
        # ORS 320.550 applies 0.1% to each worker's covered wages.
        (
            "OR",
            2019,
            "or_statewide_transit_taxable_wages",
            10_000,
            13_436,
            "or_employee_statewide_transit_tax",
            [0, 13.436, 10, 13.436],
        ),
        # At 25 workers, full deductions leave 60% of the 0.7% medical rate.
        (
            "MA",
            2026,
            "employer_total_ma_paid_leave_taxable_wages",
            100_000,
            1_000_000,
            "employer_total_additional_state_payroll_tax",
            [0, 4_200, 420, 4_200],
        ),
        # Ordinary wages still drive the estimate when covered wages are absent.
        (
            "OR",
            2019,
            "employment_income",
            10_000,
            13_436,
            "or_employee_statewide_transit_tax",
            [0, 13.436, 10, 13.436],
        ),
    ],
)
def test_payroll_axis_preserves_other_household(
    container, state, year, axis_name, maximum, reported, tax, expected
):
    from copy import deepcopy

    people = {
        key: (
            {"employment_income": {year: 13_436}}
            if state == "OR"
            else {
                "employer_headcount": {year: 25},
                "employer_state_payroll_premium_deduction_share": {year: 1},
            }
        )
        for key in ("first", "second")
    }
    people["second"][axis_name] = {year: reported}
    axis = {
        "name": axis_name,
        "period": str(year),
        "index": 0,
        "min": 0,
        "max": maximum,
        "count": 2,
    }
    axes = container([container([axis])])
    original = deepcopy(axes)
    simulation = Simulation(
        situation={
            "people": people,
            "households": {
                key: {"members": [key], "state_code": {year: state}} for key in people
            },
            "axes": axes,
        }
    )
    assert simulation.calculate(tax, year) == pytest.approx(expected)
    assert axes == original


def test_payroll_routing_copies_mixed_axes():
    from copy import deepcopy

    from policyengine_us.variables.input.employer_payroll import route_payroll_overrides

    covered = {"name": "or_statewide_transit_taxable_wages", "index": 1}
    ordinary = {"name": "employment_income", "index": 0}
    axes = [(covered, ordinary)]
    original = deepcopy(axes)
    situation = {"axes": axes}
    route_payroll_overrides(situation)
    assert axes == original
    assert list(situation["axes"][0]) == [
        {**covered, "name": "_or_statewide_transit_taxable_wages_override"},
        ordinary,
    ]


@pytest.mark.parametrize(
    ("full_year", "employee", "employer"),
    [
        (False, [0, 45.36], [0, 44.64]),
        (True, [181.44, 181.44], [178.56, 178.56]),
    ],
)
def test_ma_2019_zero_and_omitted_quarter(full_year, employee, employer):
    reform = None
    if full_year:
        october_terms = {
            "family_rate": 0.0013,
            "medical_rate": 0.0062,
            "family_employee_share": 1,
            "medical_employee_share": 0.4,
            "employer_headcount_threshold": 25,
        }
        reform = tuple(
            set_parameter(
                f"gov.states.ma.tax.payroll.paid_leave.{name}", value, start="2019-01"
            )
            for name, value in october_terms.items()
        )
    worker = dict(employment_income=48_000, employer_ma_paid_leave_covered_workers=25)
    sim = _ma_simulation(
        2019, [dict(worker, ma_paid_leave_2019_q4_wages=0), worker], reform
    )
    # Apply 0.378% and 0.372% to $0 or $12,000 in Q4, or $48,000 all year.
    assert sim.calculate("ma_employee_paid_leave_contribution", 2019) == pytest.approx(
        employee
    )
    assert sim.calculate("ma_employer_paid_leave_contribution", 2019) == pytest.approx(
        employer
    )


@pytest.mark.parametrize(
    ("term", "value"),
    [
        ("medical_rate", 0),
        ("medical_employee_share", 0),
        ("employer_headcount_threshold", 26),
    ],
)
def test_ma_november_terms_after_cap(term, value):
    reform = set_parameter(
        f"gov.states.ma.tax.payroll.paid_leave.{term}", value, start="2026-11"
    )
    worker = dict(employment_income=400_000, employer_ma_paid_leave_covered_workers=25)
    records = [worker, dict(worker, ma_paid_leave_excluded=True)]
    # The first $184,500 is paid by June, at 0.46% and 0.42%.
    employee = [848.70, 0]
    employer = [774.90, 0]
    if term == "medical_rate":
        # Through October, A = 10/12 of pay. Only the family rate applies
        # to the remaining base in November and December.
        records.extend(
            [dict(worker, employment_income=pay) for pay in (200_000, 60_000)]
        )
        employee.extend([798.77, 248])
        employer.extend([700, 210])
        # Annual overrides apply only to the household entering them.
        records.extend(
            [
                dict(worker, ma_paid_leave_taxable_wages=60_000),
                dict(worker, ma_employee_paid_leave_contribution_rate=0),
                dict(worker, ma_employer_paid_leave_contribution_rate=0),
                dict(worker, employer_state_payroll_premium_deduction_share=0.5),
                dict(worker, employer_ma_paid_leave_covered_workers=0),
                dict(employment_income=400_000),
            ]
        )
        employee.extend([248, 0, 848.70, 424.35, 848.70, 848.70])
        employer.extend([210, 774.90, 0, 1199.25, 0, 774.90])
    sim = _ma_simulation(2026, records, reform)
    assert sim.calculate("ma_employee_paid_leave_contribution", 2026) == pytest.approx(
        employee, abs=0.005
    )
    assert sim.calculate("ma_employer_paid_leave_contribution", 2026) == pytest.approx(
        employer, abs=0.005
    )


def test_ma_constant_terms_at_worker_and_wage_limits():
    records = [
        dict(employment_income=60_000, employer_ma_paid_leave_covered_workers=n)
        for n in (24, 25, 26)
    ]
    records.extend(
        dict(employment_income=pay, employer_ma_paid_leave_covered_workers=25)
        for pay in (184_499.99, 184_500, 184_500.01)
    )
    sim = _ma_simulation(2026, records)
    # min(pay, $184,500) times 0.46% and, at 25 or more, 0.42%.
    assert sim.calculate("ma_employee_paid_leave_contribution", 2026) == pytest.approx(
        [276] * 3 + [848.70] * 3, abs=0.005
    )
    assert sim.calculate("ma_employer_paid_leave_contribution", 2026) == pytest.approx(
        [0, 252, 252] + [774.90] * 3, abs=0.005
    )
