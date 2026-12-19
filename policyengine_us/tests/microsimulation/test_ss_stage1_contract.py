"""The data-year projection's input contract, one case per row.

With the switch on, every shape the contract in
policyengine_us/tools/social_security/data_year_projection.py accepts runs,
and every shape it refuses raises ``Stage1InputError``: one case per row
and per name on its absent list, plus the per-record rules. With the switch
off, stored data-year inputs are checked only where they are stored. YAML
cases cannot expect an error, and the dataset rows need datasets. Each
simulation is released after its case. The module's systems are built once
and frozen out of the cycle collector, so each release walks only what its
case made.
"""

import collections
import gc
import re
from enum import Enum
from functools import cache

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, event, example, given, settings
from hypothesis import strategies as st
from policyengine_core.periods import Instant, Period
from policyengine_core.periods import period as core_period

from policyengine_us.tools.social_security.data_year_projection import (
    ABSENT,
    CALENDAR_INPUTS,
    PROJECTION_OUTPUTS,
    Stage1InputError,
)
from policyengine_us.tools.social_security.stage1_gate import WATCHED

PREFIX = "social_security_retirement"
DATA_YEAR = f"{PREFIX}_data_year"
AMOUNT = f"{PREFIX}_data_year_reported"
AGE = f"{PREFIX}_data_year_age"
MARKER = "projected_year_reweighted"
GROWN = f"{PREFIX}_grown"
GROWN_FLAG = f"{PREFIX}_grown_from_data_year"
# Fixed age 70 from 2024 to 2029, as in the YAML cases.
EXPECTED_2029 = 24_613.62
GROUP_ENTITIES = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
AGES = [62, 70, 85]


@pytest.fixture(scope="module")
def switched_system():
    return shared_system("2024-01-01.2100-12-31")


@pytest.fixture(scope="module", autouse=True)
def frozen_systems():
    """Freeze the base system here and each shared system as it is built."""
    enabled = gc.isenabled()
    gc.collect()
    gc.freeze()
    gc.disable()
    yield
    gc.unfreeze()
    if enabled:
        gc.enable()


@pytest.fixture(autouse=True)
def release():
    """Collect what each case made once it ends."""
    yield
    gc.collect()


def record(**inputs):
    return {
        "age": {2029: 70},
        DATA_YEAR: {2029: 2024},
        AMOUNT: {2029: 20_000},
        **inputs,
    }


def situation(*people):
    names = [f"p{i}" for i in range(len(people))]
    return {
        "people": dict(zip(names, people)),
        "households": {"h": {"members": names}},
    }


def calculate(system, people, request=2029, after=None):
    from policyengine_us import Simulation

    simulation = Simulation(situation=situation(*people), tax_benefit_system=system)
    if after is not None:
        after(simulation)
    try:
        return np.asarray(simulation.calculate("social_security_retirement", request))
    finally:
        del simulation
        gc.collect()


def store(name, value=None, period=2029):
    """Store ``name`` after loading, so a public amount stays visible."""

    def after(simulation):
        variable = simulation.tax_benefit_system.variables[name]
        count = simulation.get_variable_population(name).count
        if value is not None:
            values = np.array([value] * count)
        elif variable.value_type.__name__ == "Enum":
            values = np.array([variable.default_value.name] * count)
        else:
            values = np.array([variable.default_value] * count)
        key = "eternity" if variable.definition_period == "eternity" else period
        simulation.set_input(name, key, values)

    return after


# Each accepted household shape: inputs, request and the amount it pays.
ACCEPTED = {
    "data-year form": ([record()], 2029, [EXPECTED_2029]),
    "under 62, data-year form only": (
        [record(age={2029: 61})],
        2029,
        [20_000 * 2_313 / 1_905.31],
    ),
    "both forms, equal in the data year": (
        [record(social_security_retirement_reported={2024: 20_000})],
        2029,
        [EXPECTED_2029],
    ),
    "one month": ([record()], "2029-01", None),
    "a mixed record on the reported route": (
        [
            {
                "age": {2029: 70},
                "social_security_retirement_reported": {2024: 20_000},
                "social_security_survivors_reported": {2024: 5_000},
            }
        ],
        2029,
        [26_390.27],
    ),
}


@pytest.mark.parametrize("case", ACCEPTED)
def test_an_accepted_household_shape_runs(case, switched_system):
    people, request, expected = ACCEPTED[case]
    paid = calculate(switched_system, people, request)
    if expected is None:
        assert np.all(paid > 0)
    else:
        assert paid == pytest.approx(expected, abs=0.01)


def _masked(simulation):
    simulation.set_input(AMOUNT, 2029, np.ma.masked_array([20_000.0], mask=[True]))


# Each refused household shape: inputs, request and a hook run after loading.
REFUSED = {
    # Request row.
    "twelve months from July": ([record()], "year:2029-07", None),
    "a year from January 15": ([record()], "year:2029-01-15", None),
    "two years": ([record()], "year:2029:2", None),
    "three months": ([record()], "month:2029-01:3", None),
    "a day": ([record()], "day:2029-01-01", None),
    "a month from its fifteenth day": ([record()], "month:2029-07-15", None),
    # Keys row.
    "data year for twelve months from July": (
        [record(**{DATA_YEAR: {2029: 2024, "year:2029-07": 2024}})],
        2029,
        None,
    ),
    "age for twelve months from July": (
        [record(age={2029: 70, "year:2029-07": 70})],
        2029,
        None,
    ),
    # Arrays row.
    "masked data-year amount": ([record()], 2029, _masked),
    "fractional data year": ([record(**{DATA_YEAR: {2029: 2024.5}})], 2029, None),
    "data year of 10,000 or more": (
        [record(**{DATA_YEAR: {2029: 20_240}})],
        2029,
        None,
    ),
    "negative data-year amount": ([record(**{AMOUNT: {2029: -1}})], 2029, None),
    "negative sibling amount": (
        [record(social_security_survivors_reported={2029: -1})],
        2029,
        None,
    ),
    "negative age, public amount only": (
        [{"age": {2029: -1}, "social_security_retirement_reported": {2029: 20_000}}],
        2029,
        None,
    ),
    # Data-year row: inputs keyed to one year and scored in a later one.
    "data-year inputs for an earlier year only": (
        [{"age": {2029: 70}, DATA_YEAR: {2024: 2024}, AMOUNT: {2024: 20_000}}],
        2029,
        None,
    ),
    # Marker row.
    "marker other than 0 or 1": ([record()], 2029, store(MARKER, 0.5)),
    # Per-record rules.
    "data-year amount without a data year": (
        [{"age": {2029: 70}, AMOUNT: {2029: 20_000}}],
        2029,
        None,
    ),
    "data-year age above the age in t": (
        [record(**{AGE: {2029: 72}})],
        2029,
        None,
    ),
    "covered public amount without a data year": (
        [{"age": {2029: 70}, "social_security_retirement_reported": {2029: 20_000}}],
        2029,
        None,
    ),
    "data-year form only, mixed in the data year": (
        [record(social_security_survivors_reported={2024: 5_000, 2029: 0})],
        2029,
        None,
    ),
    "data-year form only, future data year": (
        [record(**{DATA_YEAR: {2029: 2030}})],
        2029,
        None,
    ),
    "both forms, different in the data year": (
        [record(social_security_retirement_reported={2024: 19_000})],
        2029,
        None,
    ),
    "both forms, different in the data year, none for t": (
        [record(social_security_retirement_reported={2024: 19_000, 2029: 0})],
        2029,
        None,
    ),
}


@pytest.mark.parametrize("case", REFUSED)
def test_a_refused_household_shape_raises(case, switched_system):
    people, request, after = REFUSED[case]
    with pytest.raises(Stage1InputError):
        calculate(switched_system, people, request, after)


def test_default_tree_skips_lookup_for_every_watched_name(monkeypatch):
    """WATCHED grows by the two growth outputs alone, and the default hook
    hands each watched call to Core before it looks the request up."""
    from policyengine_us import Simulation
    from policyengine_us.tools import social_security_inputs

    before = {
        PREFIX,
        f"{PREFIX}_base",
        f"{PREFIX}_projected",
        f"{PREFIX}_projected_from_data_year",
        f"{PREFIX}_data_year_pia",
    }
    assert WATCHED == before | {GROWN, GROWN_FLAG}
    assert set(PROJECTION_OUTPUTS) == WATCHED - {PREFIX, f"{PREFIX}_base"}
    assert set(PROJECTION_OUTPUTS) <= set(ABSENT)

    def fail(*args, **kwargs):
        pytest.fail("the default tree looked up a watched request")

    simulation = Simulation(situation=situation(PUBLIC_2029))
    monkeypatch.setattr(social_security_inputs, "_watched_request", fail)
    for name in sorted(WATCHED):
        simulation.calculate(name, 2029)


def test_a_direct_request_for_growth_checks_the_arrays(switched_system):
    """The hook checks presence. Only the full check reads the data year."""
    from policyengine_us import Simulation

    person = record(age={2029: 61}, **{DATA_YEAR: {2029: 2024.5}})
    simulation = Simulation(
        situation=situation(person), tax_benefit_system=switched_system
    )
    with pytest.raises(Stage1InputError, match=f"{DATA_YEAR} for 2029"):
        simulation.calculate(GROWN, 2029)


def test_growth_outputs_are_zero_with_the_switch_off():
    from policyengine_us import Simulation

    simulation = Simulation(situation=situation(record(age={2029: 61})))
    assert simulation.calculate(GROWN, 2029).tolist() == [0.0]
    assert simulation.calculate(GROWN_FLAG, 2029).tolist() == [False]


def test_growth_pays_the_same_amount_in_both_forms(switched_system):
    """Only the second record has a public amount in t. Neither takes the
    stored PIA-ratio factor."""
    from policyengine_us import Simulation

    people = situation(
        record(age={2029: 61}),
        record(age={2029: 61}, social_security_retirement={2029: 26_390.27}),
    )
    simulation = Simulation(situation=people, tax_benefit_system=switched_system)
    store(f"{PREFIX}_pia_ratio_factor", 2.0)(simulation)
    expected = 20_000 * 2_313 / 1_905.31
    public = simulation.calculate(f"{PREFIX}_reported", 2029)
    assert list(public) == pytest.approx([0, 26_390.27], abs=0.01)
    assert simulation.calculate(GROWN_FLAG, 2029).tolist() == [True, True]
    for name in (GROWN, f"{PREFIX}_base", PREFIX):
        paid = simulation.calculate(name, 2029)
        assert list(paid) == pytest.approx([expected, expected], abs=0.01)


def test_only_a_sibling_in_the_data_year_rules_out_growth(switched_system):
    from policyengine_us import Simulation

    people = situation(
        record(social_security_survivors_reported={2024: 0, 2029: 5_000}),
        record(social_security_survivors_reported={2024: 5_000, 2029: 0}),
        record(
            social_security_survivors_reported={2029: 5_000},
            **{DATA_YEAR: {2029: 2029}},
        ),
        record(),
    )
    simulation = Simulation(situation=people, tax_benefit_system=switched_system)
    flags = simulation.calculate(GROWN_FLAG, 2029)
    assert flags.tolist() == [True, False, False, False]
    assert list(simulation.calculate(GROWN, 2029)) == pytest.approx(
        [20_000 * 2_313 / 1_905.31, 0, 0, 0], abs=0.01
    )


def test_growth_checks_a_sibling_amount_held_only_in_d(switched_system):
    person = record(social_security_disability_reported={2024: -1, 2029: 0})
    with pytest.raises(Stage1InputError, match="disability_reported for 2024"):
        calculate(switched_system, [person])


def test_growth_reads_each_data_year_and_both_ages(switched_system):
    # Under 62 in d only, then eligibility before 1983 in d only, then
    # eligibility before 1983 in t only (the extra year for a birthday).
    people = [
        record(age={2029: 66}, **{AGE: {2029: 61}}),
        record(age={2029: 105}, **{DATA_YEAR: {2029: 2025}}),
        record(age={2029: 109}, **{AGE: {2029: 103}}),
        record(age={2029: 61}, **{DATA_YEAR: {2029: 2023}}),
        record(age={2029: 61}, **{DATA_YEAR: {2029: 2027}}),
    ]
    averages = [1_905.31, 1_975.34, 1_905.31, 1_825.14, 2_161]
    paid = calculate(switched_system, people)
    expected = [20_000 * 2_313 / average for average in averages]
    assert list(paid) == pytest.approx(expected, abs=0.01)


def test_growth_in_the_data_year_needs_no_average(switched_system, monkeypatch):
    from policyengine_us.tools.social_security import data_year_projection

    def fail(*args):
        pytest.fail("growth read an average in the data year")

    monkeypatch.setattr(data_year_projection, "_retired_worker_averages", fail)
    person = {"age": {2038: 61}, DATA_YEAR: {2038: 2038}, AMOUNT: {2038: 20_000}}
    assert list(calculate(switched_system, [person], 2038)) == [20_000]


@pytest.mark.parametrize("d,t,missing", [(2022, 2029, 2021), (2024, 2038, 2037)])
def test_growth_refuses_an_unpublished_december(switched_system, d, t, missing):
    person = {"age": {t: 61}, DATA_YEAR: {t: d}, AMOUNT: {t: 20_000}}
    with pytest.raises(ValueError, match=f"December {missing}"):
        calculate(switched_system, [person], t)


def test_a_watched_calculation_while_inputs_load_is_refused(
    switched_system, monkeypatch
):
    """Core runs an input handler while the builder loads, and the handler may
    calculate. With the switch on, a watched variable it asks for is refused:
    the loader has not yet routed public amounts, and core would keep the
    result for every later request."""
    from policyengine_us import Simulation

    def handler(holder, period, array):
        holder.simulation.calculate(f"{PREFIX}_base", 2029)

    variable = switched_system.get_variable("employment_income_before_lsr")
    monkeypatch.setattr(variable, "set_input", handler)
    loading = situation(record(employment_income={"2029-07": 1.0}))
    with pytest.raises(Stage1InputError, match="while a simulation's inputs load"):
        Simulation(situation=loading, tax_benefit_system=switched_system)


def test_a_situation_copied_from_a_dataset_meets_the_dataset_rows(switched_system):
    """A snapshot or extracted situation of a dataset simulation carries its
    mark, and is held to the rows the simulation it copies is held to: here
    the marker, for a record projected from an earlier data year."""
    from policyengine_us import Simulation

    copied = {**situation(record()), "_dataset_inputs": True}
    simulation = Simulation(situation=copied, tax_benefit_system=switched_system)
    try:
        with pytest.raises(Stage1InputError, match="reweighted for every household"):
            simulation.calculate(PREFIX, 2029)
    finally:
        del simulation
        gc.collect()


def test_the_absent_list_holds_each_lever_input_and_factor():
    """Named here, not read from the list: each component's first COLA
    month, entitlement month and withheld COLA, and the four lever factors
    the retirement amount reads."""
    components = ("retirement", "survivors", "dependents", "disability")
    fields = ("first_cola_month", "entitlement_month", "cola_withheld")
    named = {
        f"social_security_{component}_{field}"
        for component in components
        for field in fields
    } | {
        "social_security_retirement_joint_cola_factor",
        "social_security_across_the_board_factor",
        "social_security_retirement_payable_factor",
        "social_security_payable_factor",
    }
    assert named <= set(ABSENT)


@pytest.mark.parametrize("name", ABSENT)
def test_each_absent_input_refuses_the_run(name, switched_system):
    """Presence alone refuses: a value stored after loading, so a public
    amount stays visible as a final override."""
    with pytest.raises(Stage1InputError, match=name):
        calculate(switched_system, [record()], 2029, store(name))


def test_with_the_switch_off_the_data_year_inputs_are_checked_only_where_stored():
    """Both forms pay the public amount; data-year form alone, a data-year
    amount without a data year, and a calendar-year input beside a data-year
    input raise. Without data-year inputs a calendar-year input pays as on
    main."""
    from policyengine_us.system import system

    both = record(social_security_retirement_reported={2024: 20_000})
    assert calculate(system, [both]) == pytest.approx([26_390.27], abs=0.01)
    for people in (
        [record()],
        [{"age": {2029: 70}, AMOUNT: {2029: 20_000}}],
        [{**both, CALENDAR_INPUTS[1]: {2029: 2020}}],
    ):
        with pytest.raises(Stage1InputError):
            calculate(system, people)
    calendar = {
        "age": {2029: 70},
        "social_security_retirement_reported": {2024: 20_000},
        CALENDAR_INPUTS[1]: {2029: 2020},
    }
    calculate(system, [calendar])


# Datasets. The accepted dataset routes (a file the engine extends, a year
# file for the scoring year, multi-year datasets with one schema or several)
# are in test_ss_data_year_projection_datasets.py.

DATA_YEAR_COLUMNS = {DATA_YEAR: [2024.0] * 3, AMOUNT: [20_000.0] * 3}
PUBLIC = {"social_security_retirement": [20_000.0] * 3}


def single_year(year, columns, reweighted=None, ages=AGES):
    from policyengine_us.data import USSingleYearDataset

    ids = [1, 2, 3]
    household = {"household_id": ids, "household_weight": 1.0}
    if reweighted is not None:
        household[MARKER] = reweighted
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "age": list(ages),
                **{f"person_{entity}_id": ids for entity in GROUP_ENTITIES},
                **columns,
            }
        ),
        household=pd.DataFrame(household),
        **{
            entity: pd.DataFrame({f"{entity}_id": ids}) for entity in GROUP_ENTITIES[1:]
        },
        time_period=year,
    )


def multi_year(*years):
    from policyengine_us.data import USMultiYearDataset

    return USMultiYearDataset(datasets=list(years))


def marked(simulation):
    simulation.set_input(MARKER, 2026, np.ones(3))


def unmarked(simulation):
    pass


def half_marked(simulation):
    simulation.set_input(MARKER, 2026, np.array([1.0, 0.0, 1.0]))


def run_dataset(system, dataset, after, **kwargs):
    from policyengine_us import Microsimulation

    simulation = Microsimulation(dataset=dataset, tax_benefit_system=system, **kwargs)
    try:
        after(simulation)
        paid = simulation.calculate(
            "social_security_retirement", 2026, use_weights=False
        )
        return simulation, np.asarray(paid)
    except Exception:
        del simulation
        gc.collect()
        raise


def test_a_grown_record_needs_the_reweighting_marker(switched_system):
    """All three records grow. No projected record can trigger the check."""
    columns = {**PUBLIC, **DATA_YEAR_COLUMNS}

    def run(marker):
        dataset = single_year(2026, columns, reweighted=marker, ages=[61] * 3)
        return run_dataset(switched_system, dataset, unmarked, dataset_end_year=2026)

    with pytest.raises(Stage1InputError, match="reweighted for every household"):
        run(None)
    with pytest.raises(Stage1InputError, match="reweighted for every household"):
        run([1.0, 0.0, 1.0])
    simulation, paid = run(1.0)
    # SSA's December 2025 actual takes precedence over CBO's $2,072.
    expected = 20_000 * 2_071.30 / 1_905.31
    assert list(paid) == pytest.approx([expected] * 3, abs=0.01)
    del simulation


ACCEPTED_DATASETS = {
    # A record from an income year before the base year, which the dataset
    # does not hold: its two forms are not compared.
    "data year before the base year": (
        lambda: single_year(
            2024, {**PUBLIC, DATA_YEAR: [2023.0] * 3, AMOUNT: [20_000.0] * 3}
        ),
        marked,
        {"dataset_end_year": 2026},
    ),
}


@pytest.mark.parametrize("case", ACCEPTED_DATASETS)
def test_an_accepted_dataset_shape_projects(case, switched_system):
    dataset, after, kwargs = ACCEPTED_DATASETS[case]
    simulation, paid = run_dataset(switched_system, dataset(), after, **kwargs)
    assert np.all(paid > 0)
    assert all(
        simulation.calculate(
            "social_security_retirement_projected_from_data_year",
            2026,
            use_weights=False,
        )
    )
    del simulation
    gc.collect()


def _differing_amount():
    changed = {DATA_YEAR: [2024.0] * 3, AMOUNT: [20_000.0, 20_000.0, 21_000.0]}
    return multi_year(
        single_year(2024, DATA_YEAR_COLUMNS),
        single_year(2025, changed, reweighted=1.0),
        single_year(2026, DATA_YEAR_COLUMNS, reweighted=1.0),
    )


REFUSED_DATASETS = {
    # Data-year row: a year without the data-year inputs.
    "a held year without the data-year inputs": (
        lambda: multi_year(
            single_year(2024, PUBLIC),
            single_year(2025, DATA_YEAR_COLUMNS, reweighted=1.0),
            single_year(2026, DATA_YEAR_COLUMNS, reweighted=1.0),
        ),
        unmarked,
        {},
    ),
    # Data-year row: one record's amount differs in one year.
    "a data-year amount that differs between years": (_differing_amount, unmarked, {}),
    # Ages row: ages that advance without a data-year age.
    "ages that advance without a data-year age": (
        lambda: multi_year(
            *(
                single_year(
                    year,
                    DATA_YEAR_COLUMNS,
                    reweighted=1.0,
                    ages=[age + year - 2024 for age in AGES],
                )
                for year in (2024, 2025, 2026)
            )
        ),
        unmarked,
        {},
    ),
    # Marker row.
    "no marker for the scoring year": (
        lambda: single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}),
        unmarked,
        {"dataset_end_year": 2026},
    ),
    "a marker of 0 for one household": (
        lambda: single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}),
        half_marked,
        {"dataset_end_year": 2026},
    ),
}


@pytest.mark.parametrize("case", REFUSED_DATASETS)
def test_a_refused_dataset_shape_raises(case, switched_system):
    dataset, after, kwargs = REFUSED_DATASETS[case]
    with pytest.raises(Stage1InputError):
        run_dataset(switched_system, dataset(), after, **kwargs)


ZERO_TOTAL = {"calibration.gov.irs.soi.social_security": {"2026-01-01": 0}}


def test_with_the_switch_off_a_public_amount_aged_to_zero_counts_as_none():
    """A reform that sets the national Social Security total to zero from
    2026 ages each stored public amount to zero there. Without data-year
    inputs the run pays zero, as on main. With them, each record has a
    positive data-year amount and no positive public amount for 2026, so the
    switch-off check refuses it, though it stores both forms."""
    from policyengine_us import Microsimulation

    def paid(columns):
        simulation = Microsimulation(
            dataset=single_year(2024, columns),
            reform=ZERO_TOTAL,
            dataset_end_year=2026,
        )
        try:
            return list(
                simulation.calculate(
                    "social_security_retirement", 2026, use_weights=False
                )
            )
        finally:
            del simulation
            gc.collect()

    assert paid(PUBLIC) == [0, 0, 0]
    with pytest.raises(Stage1InputError, match="no positive public amount for 2026"):
        paid({**PUBLIC, **DATA_YEAR_COLUMNS})


def test_policyengine_py_set_input_route_is_refused(switched_system):
    """policyengine.py's loader sets each column after building, so the
    public amount stays a final override, and Stage 1 refuses the run."""
    from policyengine_us.tests.microsimulation.stage1_switch_off_cases import (
        load_like_policyengine_py,
    )

    simulation = load_like_policyengine_py(
        single_year(2026, {**PUBLIC, **DATA_YEAR_COLUMNS}, reweighted=1.0),
        tax_benefit_system=switched_system,
    )
    with pytest.raises(Stage1InputError, match="social_security_retirement"):
        simulation.calculate("social_security_retirement", 2026)
    del simulation
    gc.collect()


# The scoring years run from 2001 through 2100, on a system whose switch is
# on from 2000 through 2101. A record reported at $20,000 at age 70, in 2000
# for 2001 and in 2024 for 2100, its age held fixed.
@pytest.fixture(scope="module")
def wide_system():
    return shared_system("2000-01-01.2101-12-31")


@pytest.mark.parametrize("year", [2000, 2001, 2100, 2101])
def test_the_switch_accepts_scoring_years_from_2001_through_2100(wide_system, year):
    person = {
        "age": {year: 70},
        DATA_YEAR: {year: 2000 if year <= 2001 else 2024},
        AMOUNT: {year: 20_000},
    }
    if year in (2000, 2101):
        with pytest.raises(Stage1InputError, match="scoring year from 2001"):
            calculate(wide_system, [person], year)
    else:
        paid = calculate(wide_system, [person], year)
        assert np.all(np.isfinite(paid)) and np.all(paid > 0)


JANUARY = "2029-01-01.2100-12-31"
JULY = "2029-07-01.2100-12-31"
# Reform interval, calendar years with the switch on, and its July 1
# value for a rolling year beginning that day.
SWITCH_DATES = {
    "turns on January 1": (JANUARY, {2029, 2030}, True),
    "turns on July 1": (JULY, {2030}, True),
    "turns off July 1": ("2024-01-01.2029-06-30", {2029}, False),
    "2029-07": (JULY, {2030}, True),
    "on in 1990 only": ("1990-01-01.1990-12-31", set(), False),
}
# A covered record in both forms: its data-year amount and the public amount
# for 2029 that the reported route pays.
BOTH_FORMS_2029 = record(social_security_retirement_reported={2029: 26_390.27})


def dated_switch(*periods, off=()):
    """A system whose switch is on for ``periods`` and then off for ``off``,
    each set in turn."""
    from policyengine_core.reforms import Reform
    from policyengine_us.system import CountryTaxBenefitSystem, system

    values = {period: True for period in periods}
    values.update({period: False for period in off})
    reform = Reform.from_dict(
        {"gov.simulation.project_reported_social_security_retirement": values},
        country_id="us",
    )
    if system.can_derive_reform_systems():
        return system.derive_reform_system(reform)
    return CountryTaxBenefitSystem(reform=reform)


def shared_system(interval, *, compact=False):
    """Build only the systems a selection uses, before freezing their trees."""
    system = dated_switch(interval)
    if compact:
        switch = (
            system.parameters.gov.simulation.project_reported_social_security_retirement
        )
        switch.update(start="2029-07", value=True)
        assert switch.values_list[0].instant_str == "2029-07"
    gc.collect()
    gc.freeze()
    return system


@pytest.fixture(scope="module")
def dated_system():
    @cache
    def get(change):
        return shared_system(SWITCH_DATES[change][0], compact=change == "2029-07")

    return get


TREES = ("off on every date", "on in 1990 only")


def tree(dated_system, name):
    from policyengine_us.system import system as main

    return main if name == "off on every date" else dated_system(name)


# Each way a run reaches the retirement amount for 2029: every one passes
# through the hook on _calculate.
ENTRY_POINTS = {
    "the year": lambda simulation: simulation.calculate(PREFIX, 2029),
    "July": lambda simulation: simulation.calculate(PREFIX, "2029-07"),
    "July divided from the year": lambda simulation: simulation.calculate_divide(
        PREFIX, "2029-07"
    ),
    "two years added": lambda simulation: simulation.calculate_add(
        PREFIX, "year:2029:2"
    ),
    "two years": lambda simulation: simulation.calculate(PREFIX, "year:2029:2"),
}


def run(system, people, request, after=None):
    """``request(simulation)`` on a household of ``people``."""
    from policyengine_us import Simulation

    simulation = Simulation(situation=situation(*people), tax_benefit_system=system)
    if after is not None:
        after(simulation)
    try:
        return np.asarray(request(simulation))
    finally:
        del simulation
        gc.collect()


@pytest.mark.parametrize("entry", ENTRY_POINTS)
def test_each_entry_point_reaches_the_contract_with_the_switch_constant(
    switched_system, entry
):
    """A claim age stored after loading is on the absent list. A request for
    two years meets the request row first."""
    claim_age = f"{PREFIX}_claim_age_months"
    match = "a request for a calendar year" if entry == "two years" else claim_age
    with pytest.raises(Stage1InputError, match=match):
        run(switched_system, [record()], ENTRY_POINTS[entry], store(claim_age))


def test_a_calculation_that_reads_no_switch_runs_where_the_switch_changes(
    dated_system,
):
    """Only a variable whose formula reads the switch is checked: an input
    is answered as stored."""
    age = run(
        dated_system("turns on July 1"),
        [BOTH_FORMS_2029],
        lambda simulation: simulation.calculate("age", 2029),
    )
    assert list(age) == [70]


@pytest.mark.parametrize(
    "periods, off",
    [
        # The control: a January 1 change raises nothing.
        ((JANUARY,), ()),
        # Set on again on July 1: a date that keeps the value is no change.
        ((JANUARY, "2029-07-01.2100-12-31"), ()),
        # Off for a range whose stop precedes its start: core lists the value
        # it restores the day after the stop ahead of the one set, so it reads
        # the switch on throughout 2029.
        ((JANUARY,), ("2029-07-02.2029-07-01",)),
    ],
    ids=[
        "turns on January 1",
        "turns on January 1, set on again July 1",
        "turns on January 1, off for a reversed range in July",
    ],
)
def test_a_switch_that_changes_only_on_january_1_projects_a_divided_month(
    dated_system, periods, off
):
    """Each case keeps the switch on for all of 2029 as Core reads it."""
    system = (
        dated_system("turns on January 1")
        if (periods, off) == ((JANUARY,), ())
        else dated_switch(*periods, off=off)
    )
    switch = (
        system.parameters.gov.simulation.project_reported_social_security_retirement
    )
    dates = {entry.instant_str for entry in switch.values_list}
    assert {period[:10] for period in (*periods, *off)} <= dates
    july = run(
        system,
        [BOTH_FORMS_2029],
        lambda simulation: simulation.calculate_divide(PREFIX, "2029-07"),
    )
    assert list(july) == pytest.approx([EXPECTED_2029 / 12], abs=0.01)


UNALIGNED = {
    "a month from its fifteenth day, divided": (
        lambda simulation: simulation.calculate_divide(PREFIX, "month:2029-07-15:1")
    ),
    "a year from July, added": (
        lambda simulation: simulation.calculate_add(PREFIX, "year:2029-07:1")
    ),
    "a year from July, added by keyword as a Period": (
        lambda simulation: simulation.calculate_add(
            variable_name=PREFIX, period=core_period("year:2029-07:1")
        )
    ),
}
# A record aged 70 in 2029 and 71 in 2030, each year from its 2024 report.
TWO_YEARS = record(
    age={2029: 70, 2030: 71},
    **{DATA_YEAR: {2029: 2024, 2030: 2024}, AMOUNT: {2029: 20_000, 2030: 20_000}},
)
PUBLIC_2029 = {"age": {2029: 70}, f"{PREFIX}_reported": {2029: 26_390.27}}


@pytest.mark.parametrize("entry", UNALIGNED)
def test_options_use_the_calendar_year(switched_system, entry):
    if "divided" in entry:
        with pytest.raises(ValueError, match="anchored mid-month") as error:
            run(switched_system, [record()], UNALIGNED[entry])
        assert not isinstance(error.value, Stage1InputError)
    else:
        paid = run(switched_system, [record()], UNALIGNED[entry])
        assert list(paid) == pytest.approx([EXPECTED_2029], abs=0.01)


def test_a_calendar_month_divided_and_calendar_years_added_match_calculate(
    switched_system,
):
    """Core refuses a monthly sum of a yearly variable with either setting."""
    from policyengine_us.system import system as main

    def requests(simulation):
        return [
            simulation.calculate(PREFIX, 2029),
            simulation.calculate(PREFIX, 2030),
            simulation.calculate_divide(PREFIX, "month:2029-07:1"),
            simulation.calculate_add(PREFIX, "year:2029:2"),
            simulation.calculate_divide(
                variable_name=PREFIX, period=core_period("month:2029-07:1")
            ),
        ]

    year, next_year, july, both, by_keyword = run(
        switched_system, [TWO_YEARS], requests
    )
    assert list(year) == pytest.approx([EXPECTED_2029], abs=0.01)
    assert list(july) == pytest.approx(list(year / 12))
    assert list(by_keyword) == pytest.approx(list(july))
    assert list(both) == pytest.approx(list(year + next_year))
    for system, person in ((switched_system, TWO_YEARS), (main, PUBLIC_2029)):
        with pytest.raises(ValueError, match="year-long periods") as error:
            run(
                system,
                [person],
                lambda simulation: simulation.calculate_add(PREFIX, "month:2029-01:12"),
            )
        assert not isinstance(error.value, Stage1InputError)


@pytest.mark.parametrize("entry", UNALIGNED)
def test_a_divide_or_add_of_another_period_is_not_checked_with_the_switch_off(
    entry,
):
    """Answered as on main: a value, or core's own error for the shape."""
    from policyengine_us.system import system as main

    try:
        run(main, [PUBLIC_2029], UNALIGNED[entry])
    except Stage1InputError:
        pytest.fail("refused with the switch off")
    except ValueError:
        pass


# Requests of other sizes: two months from a month's first day divided, and
# no years, minus one year or a year and a half added.
OTHER_SIZES = {
    "two months divided": (
        lambda simulation: simulation.calculate_divide(PREFIX, "month:2029-07:2")
    ),
    "no years added": (
        lambda simulation: simulation.calculate_add(PREFIX, "year:2029:0")
    ),
    "minus one year added": (
        lambda simulation: simulation.calculate_add(PREFIX, "year:2029:-1")
    ),
    "no years added, by a name of another string type": (
        lambda simulation: simulation.calculate_add(
            collections.UserString(PREFIX), "year:2029:0"
        )
    ),
    "a year and a half added": (
        lambda simulation: simulation.calculate_add(
            PREFIX, Period(("year", Instant((2029, 1, 1)), 1.5))
        )
    ),
}


@pytest.mark.parametrize("entry", OTHER_SIZES)
def test_options_use_core_arithmetic(switched_system, entry):
    errors = {"two months divided": ValueError, "a year and a half added": TypeError}
    if entry in errors:
        with pytest.raises(errors[entry]) as error:
            run(switched_system, [record()], OTHER_SIZES[entry])
        assert not isinstance(error.value, Stage1InputError)
    else:
        assert run(switched_system, [record()], OTHER_SIZES[entry]) == 0


def stage1_hook():
    """Find the Stage 1 hook below the package's other patches."""
    from policyengine_core.simulations import Simulation as CoreSimulation

    function = CoreSimulation._calculate
    while function.__code__.co_qualname != "_install_stage1_check.<locals>.calculate":
        function = function.__wrapped__
    return function


def answer(call, people=PUBLIC_2029, system=None):
    """``call(simulation)`` on a household of ``people``, with the switch off
    on every date unless ``system`` is given: what it returns, with its type,
    dtype and shape, or the exception's type and message and the types of
    the exceptions it was raised during (its context) and from (its
    cause)."""
    from policyengine_us import Simulation
    from policyengine_us.system import system as main

    simulation = Simulation(
        situation=situation(people), tax_benefit_system=system or main
    )
    try:
        result = call(simulation)
        values = np.asarray(result)
        return (
            "array",
            type(result),
            values.dtype.str,
            values.shape,
            values.tolist(),
        )
    except Exception as error:
        return (
            type(error),
            # Two fresh simulations differ only in where they sit in memory.
            re.sub(r" at 0x[0-9a-f]+", " at 0x", str(error)),
            type(error.__context__),
            type(error.__cause__),
        )
    finally:
        del simulation
        gc.collect()


# Each request runs on a fresh simulation. The two forms let the same
# household take either route, even when the two years use different ones.
BOTH_YEARS = {
    **TWO_YEARS,
    f"{PREFIX}_reported": {2029: 26_390.27, 2030: 27_000},
}
PIA_FACTOR = f"{PREFIX}_pia_ratio_factor"
PROJECTED_FROM_DATA_YEAR = f"{PREFIX}_projected_from_data_year"
DATA_YEAR_PIA = f"{PREFIX}_data_year_pia"


class Name(str, Enum):
    RETIREMENT = PREFIX


SWITCH_REQUESTS = {
    "the year": ENTRY_POINTS["the year"],
    "July": ENTRY_POINTS["July"],
    "July divided from the year": ENTRY_POINTS["July divided from the year"],
    "months added": lambda s: s.calculate_add(PREFIX, "month:2029-07:2"),
    "two years added": ENTRY_POINTS["two years added"],
    "rolling year": lambda s: s.calculate(PREFIX, "year:2029-07"),
    "three months of a stock": lambda s: s.calculate(DATA_YEAR_PIA, "month:2029-07:3"),
    "PIA factor": lambda s: s.calculate(PIA_FACTOR, 2029),
    "NumPy name": lambda s: s.calculate(np.array([PREFIX])[0], 2029),
    "enum name": lambda s: s.calculate(Name.RETIREMENT, 2029),
    "NumPy year": lambda s: s.calculate(
        PREFIX, Period(("year", Instant((np.int64(2029), 1, 1)), 1))
    ),
}


@pytest.fixture(scope="module", params=SWITCH_DATES)
def change(request):
    return request.param


@pytest.fixture(scope="module", params=SWITCH_REQUESTS)
def entry_point(request):
    return request.param


@pytest.fixture(scope="module")
def observed(change, entry_point, dated_system):
    """Record completed checks and formula reads in order, once per case."""
    from policyengine_us.tools.social_security import data_year_projection as projection
    from policyengine_us.tools.social_security.stage1_gate import projection_on

    system = dated_system(change)
    events = []
    original = projection.check_stage1_contract

    def check(simulation, period, *, arrays):
        result = original(simulation, period, arrays=arrays)
        if not arrays:
            events.append(("checked", simulation.tracer.stack[-1]["name"], period))
        return result

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(projection, "check_stage1_contract", check)
        for name in WATCHED | {PIA_FACTOR}:

            def read(parameters, period, name=name):
                on = projection_on(parameters, period)
                events.append(("on" if on else "off", name, period))
                return on

            for formula in system.variables[name].formulas.values():
                patch.setitem(formula.__globals__, "projection_on", read)
        result = answer(SWITCH_REQUESTS[entry_point], BOTH_YEARS, system)
    return result, events


def test_contract_precedes_each_watched_read(change, entry_point, observed):
    result, events = observed
    _, years, july = SWITCH_DATES[change]
    if entry_point == "months added":
        # Core refuses to add months of a yearly variable before calculating.
        assert result[0] is ValueError and not events, result
        return
    if entry_point == "rolling year":
        # A rolling year reads its own first day, July 1. The hook refuses it
        # before any formula reads the switch.
        if july:
            assert result[0] is Stage1InputError and "calendar year" in result[1], (
                result
            )
            assert not events
        else:
            assert not any(kind != "off" for kind, _, _ in events)
        return
    if entry_point == "three months of a stock":
        # Core answers months of a yearly stock from their calendar year, so
        # the hook reads January 1 for any number of months.
        if 2029 in years:
            assert result[0] is Stage1InputError and "calendar year" in result[1], (
                result
            )
            assert not events
        else:
            assert result[0] == "array", result
            assert events == [("off", DATA_YEAR_PIA, core_period(2029))]
        return

    assert result[0] == "array", result
    checked = set()
    reads = set()
    for kind, name, period in events:
        if kind == "checked":
            assert name in WATCHED and period.start.year in years
            checked.add((name, period))
        else:
            assert (kind == "on") == (period.start.year in years)
            if kind == "on" and name in WATCHED:
                assert (name, period) in checked, events
            reads.add((name, period))

    requested = PIA_FACTOR if entry_point == "PIA factor" else PREFIX
    assert (requested, core_period(2029)) in reads
    if entry_point == "two years added":
        assert (PREFIX, core_period(2030)) in reads
    if entry_point == "July":
        assert ((PREFIX, core_period("2029-07")) in checked) == (2029 in years)
    if entry_point == "PIA factor" and 2029 in years:
        assert (PROJECTED_FROM_DATA_YEAR, core_period(2029)) in checked
        assert (GROWN_FLAG, core_period(2029)) in checked


@pytest.fixture(scope="module")
def reference(switched_system):
    """Cache only answers from the constant trees, never simulations."""
    from policyengine_us.system import system as main

    @cache
    def get(entry, on):
        return answer(
            SWITCH_REQUESTS[entry], BOTH_YEARS, switched_system if on else main
        )

    return get


def test_each_request_matches_its_calendar_years(
    change, entry_point, observed, dated_system, reference
):
    """Compare off reads to the default tree, including Core's exact errors."""
    result, _ = observed
    _, years, july = SWITCH_DATES[change]
    if entry_point == "two years added":
        system = dated_system(change)
        amounts = [
            run(system, [BOTH_YEARS], lambda s: s.calculate(PREFIX, year))
            for year in (2029, 2030)
        ]
        assert result[0] == "array", result
        np.testing.assert_array_equal(result[-1], sum(amounts))
        if years:
            return
    on = 2029 in years
    if entry_point == "rolling year":
        on = july
    if entry_point == "months added":
        on = False
    plain = (
        "the year"
        if entry_point in ("NumPy name", "enum name", "NumPy year")
        else entry_point
    )
    assert result == reference(plain, on)


class Unreadable:
    def fail(self, *args):
        # Not an ``Exception``, so a handler for those cannot hide the read.
        pytest.fail("the hook read an argument")

    __getattribute__ = __hash__ = __eq__ = __ne__ = fail
    __lt__ = __gt__ = __le__ = __ge__ = fail


@pytest.mark.parametrize("off", [(), (JANUARY,)], ids=["default", "set off"])
def test_a_switch_off_on_every_date_passes_the_call_untouched(monkeypatch, off):
    """The inner method alone binds even a malformed call, on the default tree
    and on one where a reform sets the switch off. The hook does not look up
    which inputs are stored, which core would record as a dependency."""
    from policyengine_core.simulations import Simulation as CoreSimulation
    from policyengine_us import Simulation
    from policyengine_us.system import system as main
    from policyengine_us.tools.social_security_inputs import _install_stage1_check

    system = dated_switch(off=off) if off else main
    switch = (
        system.parameters.gov.simulation.project_reported_social_security_retirement
    )
    dates = {entry.instant_str for entry in switch.values_list}
    assert (JANUARY[:10] in dates) == bool(off)
    assert not any(entry.value for entry in switch.values_list)
    simulation = Simulation(situation=situation(PUBLIC_2029), tax_benefit_system=system)
    name, period = Unreadable(), Unreadable()
    received = []

    def record_derived(*args):
        pytest.fail("the hook looked up stored inputs")

    history = type(simulation._get_store_history())
    monkeypatch.setattr(history, "record_derived", record_derived)

    def inner(*args, **kwargs):
        received.append((args, kwargs))
        return received

    monkeypatch.setattr(CoreSimulation, "_calculate", inner)
    _install_stage1_check(CoreSimulation)
    for args, kwargs in (
        ((simulation, name, period), {}),
        ((simulation,), {"variable_name": name, "period": period}),
        ((simulation, name), {"period": period}),
        ((simulation, name, period), {"period": period}),
        ((Unreadable(), name, period), {}),
        ((), {"simulation": simulation, "variable_name": name, "period": period}),
    ):
        assert CoreSimulation._calculate(*args, **kwargs) is received
        assert len(received) == 1
        actual_args, actual_kwargs = received.pop()
        assert len(actual_args) == len(args)
        assert all(a is b for a, b in zip(actual_args, args))
        assert actual_kwargs.keys() == kwargs.keys()
        assert all(actual_kwargs[k] is v for k, v in kwargs.items())

    # While a reform is applied, reading the switch takes no private copy of
    # the borrowed tree, which only a write may do.
    from policyengine_us.spm import tree_is_shared

    policy = simulation.tax_benefit_system
    tree = policy.__dict__["shared_parameters"]
    assert tree_is_shared(tree)
    with policy.detaching_parameters():
        assert CoreSimulation._calculate(simulation, PREFIX, 2029) is received
    assert policy.__dict__["shared_parameters"] is tree
    assert len(received) == 1


def drawn_periods():
    """Every kind of period a caller can pass: none; years as integers;
    strings core parses or refuses; a float and a list; and periods built
    directly, of each unit core defines and two it does not, from dates in
    1999 through 10000, of sizes from minus one to two."""
    starts = st.builds(
        lambda year, month, day: Instant((year, month, day)),
        st.sampled_from((1999, 2000, 2029, 2100, 9999, 10000)),
        st.sampled_from((1, 7, 12)),
        st.sampled_from((1, 15, 31)),
    )
    built = st.builds(
        lambda unit, start, size: Period((unit, start, size)),
        st.sampled_from(("day", "month", "year", "eternity", "week", "quarter")),
        starts,
        st.sampled_from((-1, 0, 1, 2)),
    )
    return st.one_of(
        st.none(),
        st.sampled_from((2029, 2100, 9999, 10000, 0, -1)),
        st.sampled_from(
            (
                "2029",
                "2029-07",
                "2029-07-15",
                "month:2029-07:2",
                "year:2029-07:1",
                "year:2029:0",
                "year:9999:2",
                "day:9999-12-31:2",
                "eternity",
                "week:2029:1",
                "2029.5",
            )
        ),
        st.sampled_from((2029.5, (2029,))),
        built,
    )


CALCULATE_CALLS = {
    "positional": lambda f, s, n, p: f(s, n, p),
    "by keyword": lambda f, s, n, p: f(s, variable_name=n, period=p),
    "simulation by keyword": lambda f, s, n, p: f(
        simulation=s, variable_name=n, period=p
    ),
    "name by a keyword the method does not take": lambda f, s, n, p: f(
        s, name=n, period=p
    ),
    "a keyword the method does not take": lambda f, s, n, p: f(s, n, p, extra=1),
    "period twice": lambda f, s, n, p: f(s, n, p, period=p),
    "an argument too many": lambda f, s, n, p: f(s, n, p, None),
    "no simulation": lambda f, s, n, p: f(n, p),
    "no period": lambda f, s, n, p: f(s, n),
}

DRAWS_PER_CALL = 5

# Periods each call shape meets for a name that reads the switch, on top of
# its random draws: a calendar year, a year from July, a month, a day,
# eternity, a week (a unit core does not define), sizes zero and minus one,
# two years from 9999 and the year 10000.
PINNED_PERIODS = (
    Period(("year", Instant((2029, 1, 1)), 1)),
    Period(("year", Instant((2029, 7, 1)), 1)),
    Period(("month", Instant((2029, 7, 1)), 1)),
    Period(("day", Instant((2029, 7, 15)), 1)),
    core_period("eternity"),
    Period(("week", Instant((2029, 1, 1)), 1)),
    Period(("year", Instant((2029, 1, 1)), 0)),
    Period(("year", Instant((2029, 1, 1)), -1)),
    Period(("year", Instant((9999, 1, 1)), 2)),
    Period(("year", Instant((10000, 1, 1)), 1)),
)


def pinned(test):
    """Each pinned period for a household with a public amount, and the
    calendar year for one with data-year inputs, as explicit examples, with
    the switch on in 1990 only, where the hook reads the call. Then three
    months from the July 1 the switch turns on: the hook reads January 1, when
    it is off, and the contract would refuse them if it read July 1."""
    examples = [
        ("public amount", period, "on in 1990 only") for period in PINNED_PERIODS
    ]
    examples.append(("data-year inputs", PINNED_PERIODS[0], "on in 1990 only"))
    three_months = Period(("month", Instant((2029, 7, 1)), 3))
    examples.append(("public amount", three_months, "turns on July 1"))
    for household, period, tree_name in examples:
        test = example(
            name="social_security_retirement",
            period=period,
            household=household,
            tree_name=tree_name,
        )(test)
    return test


def kind(period):
    """A drawn period's kind, for the test's statistics."""
    unit = getattr(period, "unit", None)
    if not unit:
        return type(period).__name__
    start = getattr(period, "start", None)
    size = getattr(period, "size", None)
    anchored = unit in ("year", "month") and getattr(start, "day", 1) != 1
    if unit == "year" and getattr(start, "month", 1) != 1:
        anchored = True
    if getattr(start, "year", 0) > 9999 or (
        unit == "year" and getattr(start, "year", 0) + (size or 0) > 10000
    ):
        return f"a {unit} period past 9999"
    if isinstance(size, int) and size < 1:
        return f"a {unit} period of size {size}"
    return f"{'an anchored' if anchored else 'a'} {unit} period"


@pytest.mark.parametrize("shape", CALCULATE_CALLS)
@settings(
    max_examples=DRAWS_PER_CALL,
    deadline=None,
    derandomize=True,
    database=None,
    # The autouse fixture only collects garbage once the case ends.
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.function_scoped_fixture],
)
@given(
    name=st.sampled_from(
        (
            *sorted(WATCHED),
            PIA_FACTOR,
            None,
            1,
            ["social_security_retirement"],
            collections.UserString("social_security_retirement"),
        )
    ),
    period=drawn_periods(),
    household=st.sampled_from(("public amount", "data-year inputs")),
    tree_name=st.sampled_from(TREES),
)
@pinned
def test_with_the_switch_off_every_hooked_call_is_answered_as_before(
    dated_system, shape, name, period, household, tree_name
):
    """Compare the hook and its wrapped method on fresh simulations. The
    calls the wrapped method makes in turn skip the hook's checks too."""
    from policyengine_us.tools import social_security_inputs

    call = CALCULATE_CALLS[shape]
    hooked = stage1_hook()
    people = PUBLIC_2029 if household == "public amount" else record()
    system = tree(dated_system, tree_name)
    with pytest.MonkeyPatch.context() as patch:
        # The hook passes every call straight on where this is false.
        patch.setattr(social_security_inputs, "switch_ever_on", lambda s: False)
        before = answer(
            lambda simulation: call(hooked.__wrapped__, simulation, name, period),
            people,
            system,
        )
    after = answer(
        lambda simulation: call(hooked, simulation, name, period), people, system
    )
    event(f"tree: the switch {tree_name}")
    event(f"name: {type(name).__name__}")
    event(f"period: {kind(period)}")
    event(f"answer: {'an array' if before[0] == 'array' else before[0].__name__}")
    assert after == before


SPANNING = record(
    age={2028: 70, 2029: 70},
    social_security_retirement_reported={2024: 20_000},
)


def test_a_request_for_two_years_from_a_year_the_switch_is_off(dated_system):
    """With no input for the two years, core raises its error for a period
    longer than a year, as on main. With a reported amount stored for
    exactly the two years, the multi-year rule calculates each year's
    factors, and in 2029 the PIA-ratio factor runs the projection's checks,
    which refuse the stored period; main pays it. With that factor stored
    for 2029, its formula does not run and the period pays as on main, and
    so does a public amount stored for the two years after loading, a final
    override. ``calculate_add`` answers each year on its own: 2028 as on
    main and 2029 projected."""
    from policyengine_us.system import system as main

    on = dated_system("turns on January 1")

    def two_years(simulation):
        return simulation.calculate(PREFIX, "year:2028:2")

    for tree in (on, main):
        with pytest.raises(
            ValueError, match="must be computed for a whole year"
        ) as error:
            run(tree, [SPANNING], two_years)
        assert not isinstance(error.value, Stage1InputError)

    stored = {
        "age": {2028: 70, 2029: 70},
        f"{PREFIX}_reported": {"year:2028:2": 40_000},
    }
    with pytest.raises(Stage1InputError, match="calendar years only"):
        run(on, [stored], two_years)
    paid = run(main, [stored], two_years)
    assert np.all(np.isfinite(paid)) and np.all(paid > 0)
    factor = {**stored, f"{PREFIX}_pia_ratio_factor": {2029: 1}}
    for tree in (on, main):
        assert list(run(tree, [factor], two_years)) == list(paid)

    def public(simulation):
        simulation.set_input(PREFIX, "year:2028:2", np.array([40_000.0]))

    for tree in (on, main):
        paid_public = run(tree, [{"age": {2028: 70, 2029: 70}}], two_years, public)
        assert list(paid_public) == [40_000]

    added = run(
        on,
        [SPANNING],
        lambda simulation: simulation.calculate_add(PREFIX, "year:2028:2"),
    )
    reported_2028 = run(
        main, [SPANNING], lambda simulation: simulation.calculate(PREFIX, 2028)
    )
    assert list(added) == pytest.approx([reported_2028[0] + EXPECTED_2029], abs=0.02)
