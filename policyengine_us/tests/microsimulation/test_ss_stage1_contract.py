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
from contextlib import contextmanager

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
    Stage1InputError,
)
from policyengine_us.tools.social_security.stage1_gate import SWITCH_READERS, WATCHED

PREFIX = "social_security_retirement"
DATA_YEAR = f"{PREFIX}_data_year"
AMOUNT = f"{PREFIX}_data_year_reported"
AGE = f"{PREFIX}_data_year_age"
MARKER = "projected_year_reweighted"
# Fixed age 70 from 2024 to 2029, as in the YAML cases.
EXPECTED_2029 = 24_613.62
GROUP_ENTITIES = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
AGES = [62, 70, 85]


def switch_on():
    from policyengine_core.reforms import Reform

    return Reform.from_dict(
        {
            "gov.simulation.project_reported_social_security_retirement": {
                "2024-01-01.2100-12-31": True
            }
        },
        country_id="us",
    )


@pytest.fixture(scope="module")
def switched_system():
    from policyengine_us.system import CountryTaxBenefitSystem, system

    if system.can_derive_reform_systems():
        return system.derive_reform_system(switch_on())
    return CountryTaxBenefitSystem(reform=switch_on())


@pytest.fixture(scope="module", autouse=True)
def frozen_systems(switched_system, wide_system, dated_systems):
    """Freeze what the module keeps, its systems and the base system, and
    run the collector only where a case collects and after each case. A
    collection then walks only the objects a case made, not every parameter
    of every system, which took most of each case's time."""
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
    "data-year form only, not projected": (
        [record(age={2029: 61})],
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
    return dated_switch("2000-01-01.2101-12-31")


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


# The switch changes value only on January 1. Core answers a month from its
# calendar year, whose formulas read the switch on January 1, so a switch
# that changes on another day raises for every calculation in that year of a
# variable whose formula reads it.
MID_YEAR = {
    "turns on July 1": "2029-07-01.2100-12-31",
    "turns off July 1": "2024-01-01.2029-06-30",
}
JANUARY = "2029-01-01.2100-12-31"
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


@pytest.fixture(scope="module")
def dated_systems():
    systems = {change: dated_switch(period) for change, period in MID_YEAR.items()}
    systems["turns on January 1"] = dated_switch(JANUARY)
    systems["on in 1990 only"] = dated_switch("1990-01-01.1990-12-31")
    return systems


# The trees a call with the switch off at its start meets: the switch off
# on every date, where the hooks read nothing of the call, and on in 1990
# only, off at the start of every request the tests make and changing value
# only on January 1, where the hooks read the name and period and pass the
# call on.
TREES = ("off on every date", "on in 1990 only")


def tree(dated_systems, name):
    from policyengine_us.system import system as main

    return main if name == "off on every date" else dated_systems[name]


# Each way a run reaches the retirement amount for 2029: every one passes
# through the hook on calculate.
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


@pytest.mark.parametrize("entry", ENTRY_POINTS)
@pytest.mark.parametrize("change", MID_YEAR)
def test_a_switch_that_changes_after_january_1_raises(dated_systems, change, entry):
    with pytest.raises(Stage1InputError, match="only on January 1"):
        run(dated_systems[change], [BOTH_FORMS_2029], ENTRY_POINTS[entry])


def test_a_request_for_several_years_raises_where_the_switch_changes_in_one(
    dated_systems,
):
    """The switch is off in 2028, the request's first year, and turns on on
    July 1, 2029, a year the request also covers."""
    with pytest.raises(Stage1InputError, match="only on January 1"):
        run(
            dated_systems["turns on July 1"],
            [BOTH_FORMS_2029],
            lambda simulation: simulation.calculate(PREFIX, "year:2028:2"),
        )


def test_a_calculation_that_reads_no_switch_runs_where_the_switch_changes(
    dated_systems,
):
    """Only a variable whose formula reads the switch is checked: an input
    is answered as stored."""
    age = run(
        dated_systems["turns on July 1"],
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
    dated_systems, periods, off
):
    """Each case keeps the switch on for all of 2029 as core reads it; the
    second kills a scan that counts a date without a change, the third one
    that reads a date's entries in an order core does not."""
    system = (
        dated_systems["turns on January 1"]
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


def test_a_direct_request_of_a_switch_reader_raises_where_the_switch_changes(
    dated_systems,
):
    """The retirement PIA-ratio factor reads the switch too, and with the
    switch off on January 1 its formula calls no watched name."""
    with pytest.raises(Stage1InputError, match="only on January 1"):
        run(
            dated_systems["turns on July 1"],
            [BOTH_FORMS_2029],
            lambda simulation: simulation.calculate(
                "social_security_retirement_pia_ratio_factor", 2029
            ),
        )


# Requests that calculate_divide and calculate_add can turn into the
# calendar year 2029 before the hook on calculate sees them.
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
def test_a_divide_or_add_of_another_period_raises(switched_system, entry):
    """Core would answer each from the calendar year 2029, which the hook on
    calculate accepts."""
    with pytest.raises(Stage1InputError, match="whole calendar months"):
        run(switched_system, [record()], UNALIGNED[entry])


def test_an_add_from_july_raises_where_the_switch_changes_in_the_next_year():
    """On from January 1, 2029 through June 30, 2030: the year from July 2029
    touches that change, where the calendar year 2029, which core would sum
    alone, does not."""
    system = dated_switch("2029-01-01.2030-06-30")
    with pytest.raises(Stage1InputError, match="only on January 1"):
        run(system, [record()], UNALIGNED["a year from July, added"])
    year = run(
        system, [record()], lambda simulation: simulation.calculate(PREFIX, 2029)
    )
    assert list(year) == pytest.approx([EXPECTED_2029], abs=0.01)


def test_a_calendar_month_divided_and_calendar_years_added_match_calculate(
    switched_system,
):
    """Also by keyword with a Period. Twelve calendar months added pass the
    request row too; core refuses a monthly sum of a yearly variable itself,
    as with the switch off."""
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
def test_a_divide_or_add_of_another_size_raises(switched_system, entry):
    """Core would refuse the divide with its own error, sum the adds of no
    years or minus one year to zero, and refuse a year and a half with its
    own error."""
    with pytest.raises(Stage1InputError, match="whole calendar months"):
        run(switched_system, [record()], OTHER_SIZES[entry])


def week():
    """A period of a unit core does not define."""
    from policyengine_core.periods import Instant, Period

    return Period(("week", Instant((2029, 1, 1)), 1))


class UnhashableName(str):
    """A string name that cannot be hashed: core binds a call before it
    looks the name up."""

    __hash__ = None


class OnceUncomparable(str):
    """A string name whose first comparison fails: core compares it once as
    it looks it up, and fails."""

    __hash__ = str.__hash__

    def __eq__(self, other):
        if not getattr(self, "compared", False):
            self.compared = True
            raise TypeError("the name's first comparison")
        return str.__eq__(self, other)


class AdditionRead(RuntimeError):
    pass


class Tripwire:
    def __gt__(self, other):
        raise AdditionRead("a size's own addition ran")


class TripSize(int):
    """A whole number whose own addition, which core's last-day arithmetic
    runs, gives a value that cannot be compared."""

    def __radd__(self, other):
        return Tripwire()


def two_months_by_trip_size():
    return Period(("month", Instant((2029, 1, 1)), TripSize(2)))


# Calls the hooks pass to core, each as ``(method, call)``, where
# ``call(function, simulation)`` makes the call through ``function``: a
# keyword core does not take, the unbound method given ``self`` by keyword,
# a period given twice, an argument too many, a period of a unit core does
# not define, requests of other sizes, a name whose first comparison fails
# and a size whose own addition fails.
AS_CORE = {
    "an add by a keyword core does not take": (
        "calculate_add",
        lambda function, simulation: function(simulation, name=PREFIX, period=2029),
    ),
    "a divide by a keyword core does not take": (
        "calculate_divide",
        lambda function, simulation: function(
            simulation, name=PREFIX, period="2029-07"
        ),
    ),
    "an add given self by keyword": (
        "calculate_add",
        lambda function, simulation: function(
            self=simulation, variable_name=PREFIX, period=2029
        ),
    ),
    "a divide given self by keyword": (
        "calculate_divide",
        lambda function, simulation: function(
            self=simulation, variable_name=PREFIX, period="2029-07"
        ),
    ),
    "an add given its period twice": (
        "calculate_add",
        lambda function, simulation: function(simulation, PREFIX, 2029, period=2030),
    ),
    "a divide given an argument too many": (
        "calculate_divide",
        lambda function, simulation: function(
            simulation, PREFIX, "2029-07", False, None
        ),
    ),
    "a week added": (
        "calculate_add",
        lambda function, simulation: function(simulation, PREFIX, week()),
    ),
    "a week divided": (
        "calculate_divide",
        lambda function, simulation: function(simulation, PREFIX, week()),
    ),
    "a week calculated": (
        "_calculate",
        lambda function, simulation: function(simulation, PREFIX, week()),
    ),
    "an add by an unhashable name and a keyword core does not take": (
        "calculate_add",
        lambda function, simulation: function(
            simulation, UnhashableName(PREFIX), 2029, extra=1
        ),
    ),
    "a divide by an unhashable name and a keyword core does not take": (
        "calculate_divide",
        lambda function, simulation: function(
            simulation, UnhashableName(PREFIX), "2029-07", extra=1
        ),
    ),
    "an add of no years by a name whose first comparison fails": (
        "calculate_add",
        lambda function, simulation: function(
            simulation, OnceUncomparable(PREFIX), "year:2029:0"
        ),
    ),
    "a divide of two months by a size whose own addition fails": (
        "calculate_divide",
        lambda function, simulation: function(
            simulation, PREFIX, two_months_by_trip_size()
        ),
    ),
    **{
        f"{entry}, through the option method": (
            f"calculate_{'divide' if 'divided' in entry else 'add'}",
            lambda function, simulation, period=period: function(
                simulation, PREFIX, period
            ),
        )
        for entry, period in (
            ("two months divided", "month:2029-07:2"),
            ("no years added", "year:2029:0"),
            ("minus one year added", "year:2029:-1"),
        )
    },
}


# The Stage 1 hooks' code, by qualified name: ``_calculate`` carries the
# package's other patches above its hook, each of which keeps ``__wrapped__``.
STAGE1_HOOKS = (
    "_install_stage1_check.<locals>.calculate",
    "_check_as_asked.<locals>.option",
)


def stage1_hook(method):
    """The Stage 1 hook on ``CoreSimulation.method``."""
    from policyengine_core.simulations import Simulation as CoreSimulation

    function = getattr(CoreSimulation, method)
    while function.__code__.co_qualname not in STAGE1_HOOKS:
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


# A name whose comparisons change from one to the next is read by the hooks
# before core reads it, wherever they read the call at all.
READ_FIRST_BY_THE_HOOKS = ("an add of no years by a name whose first comparison fails",)


@pytest.mark.parametrize(
    "entry, tree_name",
    [
        (entry, tree_name)
        for tree_name in TREES
        for entry in AS_CORE
        if tree_name == "off on every date" or entry not in READ_FIRST_BY_THE_HOOKS
    ],
)
def test_with_the_switch_off_each_hooked_call_is_answered_as_before(
    dated_systems, entry, tree_name
):
    """The hook against the method it wraps, which is core's (or, for
    ``_calculate``, the compound-period rule's wrapper, as on main), on a
    fresh simulation each, with the switch off on every date and with it on
    in 1990 only. With it off on every date, the hook reads nothing of the
    call, so even a name whose first comparison fails meets core first."""
    method, call = AS_CORE[entry]
    hooked = stage1_hook(method)
    system = tree(dated_systems, tree_name)
    before = answer(
        lambda simulation: call(hooked.__wrapped__, simulation), system=system
    )
    assert answer(lambda simulation: call(hooked, simulation), system=system) == before


# Periods off at their start that reach no calendar year in which the
# switch changes, each with the dated system it meets: a week (a unit core
# does not define) and minus one month before a switch that turns on July 1,
# 2029, and from August 2029, after one that turns off July 1, no months, no
# days, minus one month and a week.
# Each is built, as ``calculate`` passes a period to ``_calculate``.
OUT_OF_REACH = {
    "a week in 2028": ("turns on July 1", Period(("week", Instant((2028, 1, 1)), 1))),
    "minus one month from January 2028": (
        "turns on July 1",
        core_period("month:2028-01:-1"),
    ),
    "no months from August": ("turns off July 1", core_period("month:2029-08:0")),
    "no days from August 1": ("turns off July 1", core_period("day:2029-08-01:0")),
    "minus one month from August": (
        "turns off July 1",
        core_period("month:2029-08:-1"),
    ),
    "a week from August 1": (
        "turns off July 1",
        Period(("week", Instant((2029, 8, 1)), 1)),
    ),
}


@pytest.mark.parametrize("entry", OUT_OF_REACH)
@pytest.mark.parametrize("method", ("_calculate", "calculate_divide", "calculate_add"))
def test_a_switch_change_in_a_year_a_period_does_not_reach_leaves_it_to_core(
    dated_systems, method, entry
):
    """With the switch off at a period's start, the hook refuses a request
    only for a change in a calendar year the period reaches. A period of a
    unit core does not define, or of a size below one, reaches none, so
    each hook answers it as the method it wraps does, where the switch turns
    on or off July 1 in another year or the same one."""
    change, period = OUT_OF_REACH[entry]
    hooked = stage1_hook(method)
    system = dated_systems[change]
    before = answer(
        lambda simulation: hooked.__wrapped__(simulation, PREFIX, period),
        system=system,
    )
    assert (
        answer(lambda simulation: hooked(simulation, PREFIX, period), system=system)
        == before
    )


# Periods off at their start that reach 2029, in which the switch turns on
# July 1, read by the hooks from plain copies: two days from December 31,
# 2028, of a size given as a float, and two months from January 2029, of a
# size whose own addition fails.
REACHED_BY_A_PLAIN_COPY = {
    "two days of a float size": lambda: Period(("day", Instant((2028, 12, 31)), 2.0)),
    "two months of a size whose own addition fails": two_months_by_trip_size,
}


@pytest.mark.parametrize("entry", REACHED_BY_A_PLAIN_COPY)
@pytest.mark.parametrize("method", ("_calculate", "calculate_divide", "calculate_add"))
def test_a_period_read_from_plain_copies_raises_where_the_switch_changes(
    dated_systems, method, entry
):
    """Each hook reads the period's unit, first day and size as plain values,
    so a whole float size counts as its whole number and a size's own
    arithmetic never runs: each request reaches 2029 and is refused before
    the method it wraps runs."""
    from policyengine_us import Simulation

    hooked = stage1_hook(method)
    simulation = Simulation(
        situation=situation(PUBLIC_2029),
        tax_benefit_system=dated_systems["turns on July 1"],
    )
    try:
        with pytest.raises(Stage1InputError, match="2029-07-01"):
            hooked(simulation, PREFIX, REACHED_BY_A_PLAIN_COPY[entry]())
    finally:
        del simulation
        gc.collect()


def blocked_name():
    """A watched name whose comparison with another variable that reads the
    switch fails: that variable is the first the hook's set of them gives,
    so a hook that compared the name with each in turn would meet it
    first."""
    readers = list(SWITCH_READERS)
    blocker = readers[0]
    target = next(name for name in readers[1:] if name in WATCHED)

    class Blocked(str):
        __hash__ = str.__hash__

        def __eq__(self, other):
            if isinstance(other, str) and str.__eq__(other, blocker):
                raise TypeError("compared with another variable")
            return str.__eq__(self, other)

    return Blocked(target)


class AgeName(str):
    """``age``, which also compares equal to the retirement amount's name."""

    __hash__ = str.__hash__

    def __eq__(self, other):
        return str.__eq__(self, other) is True or other == PREFIX


def test_with_the_switch_on_a_name_is_read_as_core_finds_it(dated_systems):
    """Core finds a variable by a dictionary lookup of the name, and so does
    the hook, so a name of another string type is read as the variable core
    calculates, whatever else it compares equal to. With the switch on in
    2029, an add of no years of ``age``, by a name that also compares equal
    to the retirement amount's, is answered as without the hook; one of a
    watched variable, by a name whose comparison with another variable that
    reads the switch fails, is refused."""
    from policyengine_us import Simulation

    system = dated_systems["turns on January 1"]
    hooked = stage1_hook("calculate_add")

    def add(function, name):
        return lambda simulation: function(simulation, name, "year:2029:0")

    before = answer(add(hooked.__wrapped__, AgeName("age")), system=system)
    assert before[0] == "array"
    assert answer(add(hooked, AgeName("age")), system=system) == before
    simulation = Simulation(situation=situation(PUBLIC_2029), tax_benefit_system=system)
    try:
        with pytest.raises(Stage1InputError, match="whole calendar months"):
            hooked(simulation, blocked_name(), "year:2029:0")
    finally:
        del simulation
        gc.collect()


def test_each_hook_binds_a_call_as_the_method_it_wraps():
    """Each hook binds a call with a function of the signature of the method
    it wraps before reading it, so a call that method would not bind
    reaches it unchecked: core's signature for the option methods, and for
    ``_calculate`` the compound-period rule's wrapper's own."""
    import inspect

    from policyengine_us.tools.social_security_inputs import (
        _as_calculate_binds,
        _as_core_binds,
    )

    def shape(function, follow_wrapped=True):
        signature = inspect.signature(function, follow_wrapped=follow_wrapped)
        return [
            (parameter.name, parameter.kind, parameter.default)
            for parameter in signature.parameters.values()
        ]

    for method in ("calculate_divide", "calculate_add"):
        assert shape(_as_core_binds) == shape(stage1_hook(method).__wrapped__)
    beneath = stage1_hook("_calculate").__wrapped__
    assert shape(_as_calculate_binds) == shape(beneath, follow_wrapped=False)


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


# Special methods a spy leaves unrecorded: those that build, describe or
# pickle it, and its class.
UNSPIED = frozenset(
    {
        "__class__",
        "__class_getitem__",
        "__delattr__",
        "__dir__",
        "__getattribute__",
        "__getnewargs__",
        "__getstate__",
        "__init__",
        "__init_subclass__",
        "__new__",
        "__reduce__",
        "__reduce_ex__",
        "__setattr__",
        "__sizeof__",
        "__subclasshook__",
    }
)
SPIED = []


def spy(kind, base):
    """A subclass of ``base`` whose instances record in ``SPIED`` each
    attribute read and each special method run on them."""

    def recorded(attribute):
        method = getattr(base, attribute)

        def record(self, *args, **kwargs):
            SPIED.append((kind, attribute))
            return method(self, *args, **kwargs)

        return record

    namespace = {
        attribute: recorded(attribute)
        for attribute in dir(base)
        if attribute.startswith("__")
        and attribute not in UNSPIED
        and callable(getattr(base, attribute))
    }

    def getattribute(self, attribute):
        SPIED.append((kind, attribute))
        return base.__getattribute__(self, attribute)

    namespace["__getattribute__"] = getattribute
    return type(f"Spied{base.__name__}", (base,), namespace)


class Whole:
    """A whole number by its own ``__index__``, which reading it as one
    runs."""

    def __index__(self):
        return 1


@contextmanager
def answered_by(hooked, stand_in):
    """``hooked`` with ``stand_in`` as the method beneath it."""
    cell = hooked.__closure__[hooked.__code__.co_freevars.index("inner")]
    inner = cell.cell_contents
    cell.cell_contents = stand_in
    try:
        yield
    finally:
        cell.cell_contents = inner


@pytest.mark.parametrize("method", ("_calculate", "calculate_divide", "calculate_add"))
def test_with_the_switch_off_on_every_date_a_hook_reads_nothing_of_a_call(method):
    """With the switch off on every date, each hook passes a call to the
    method beneath it without reading its name or period, and reads nothing
    of an object other than a core simulation given as the simulation: spies
    of the name, of the period built and as a string, and of that object
    record no attribute read and no special method, and the method beneath
    receives the very objects passed, positional or by keyword. The period's
    size is a spy too, read as a whole number only through its own
    ``__index__``."""
    from policyengine_us import Simulation

    spied_string = spy("name or period", str)
    spied_period = spy("period", Period)
    spied_object = spy("simulation", object)
    spied_size = spy("size", Whole)
    hooked = stage1_hook(method)
    received = []

    def stand_in(*args, **kwargs):
        received.append((args, kwargs))
        return received

    simulation = Simulation(situation=situation(PUBLIC_2029))
    try:
        for given in (simulation, spied_object()):
            for period in (
                spied_period(("year", Instant((2029, 1, 1)), spied_size())),
                spied_string("2029"),
            ):
                name = spied_string(PREFIX)
                for args, kwargs in (
                    ((given, name, period), {}),
                    ((given,), {"variable_name": name, "period": period}),
                ):
                    SPIED.clear()
                    received.clear()
                    with answered_by(hooked, stand_in):
                        result = hooked(*args, **kwargs)
                    reads = list(SPIED)
                    assert reads == []
                    assert result is received and len(received) == 1
                    passed_args, passed_kwargs = received[0]
                    assert len(passed_args) == len(args)
                    assert all(a is b for a, b in zip(passed_args, args))
                    assert sorted(passed_kwargs) == sorted(kwargs)
                    assert all(passed_kwargs[key] is kwargs[key] for key in kwargs)
    finally:
        SPIED.clear()
        received.clear()
        del simulation
        gc.collect()


# Calls as callers make them, each ``call(function, simulation, name,
# period)``: to ``calculate_divide`` or ``calculate_add``, positional, by
# keyword, unbound with ``self`` by keyword, with ``decode_enums``, by
# keywords core does not take, with an argument given twice or one too
# many, without a period or without a simulation; and to ``_calculate``,
# the same where its signature allows.
OPTION_CALLS = {
    "positional": lambda f, s, n, p: f(s, n, p),
    "by keyword": lambda f, s, n, p: f(s, variable_name=n, period=p),
    "self by keyword": lambda f, s, n, p: f(self=s, variable_name=n, period=p),
    "decode_enums": lambda f, s, n, p: f(s, n, p, True),
    "decode_enums by keyword": lambda f, s, n, p: f(s, n, period=p, decode_enums=True),
    "name by a keyword core does not take": lambda f, s, n, p: f(s, name=n, period=p),
    "a keyword core does not take": lambda f, s, n, p: f(s, n, p, extra=1),
    "period twice": lambda f, s, n, p: f(s, n, p, period=p),
    "an argument too many": lambda f, s, n, p: f(s, n, p, False, None),
    "no period": lambda f, s, n, p: f(s, n),
    "no simulation": lambda f, s, n, p: f(n, p),
}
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
    "an argument too many": lambda f, s, n, p: f(s, n, p, None),
    "no period": lambda f, s, n, p: f(s, n),
}


CALLS = {
    **{
        (method, shape): call
        for method in ("calculate_divide", "calculate_add")
        for shape, call in OPTION_CALLS.items()
    },
    **{("_calculate", shape): call for shape, call in CALCULATE_CALLS.items()},
}


# The draws for each call shape, of 29 in all.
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
    the switch on in 1990 only, where the hooks read the call."""
    examples = [("public amount", period) for period in PINNED_PERIODS]
    examples.append(("data-year inputs", PINNED_PERIODS[0]))
    for household, period in examples:
        test = example(
            name="social_security_retirement",
            period=period,
            household=household,
            tree_name="on in 1990 only",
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


@pytest.mark.parametrize("method, shape", CALLS)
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
            *sorted(SWITCH_READERS),
            None,
            1,
            ["social_security_retirement"],
            collections.UserString("social_security_retirement"),
            UnhashableName("social_security_retirement"),
        )
    ),
    period=drawn_periods(),
    household=st.sampled_from(("public amount", "data-year inputs")),
    tree_name=st.sampled_from(TREES),
)
@pinned
def test_with_the_switch_off_every_hooked_call_is_answered_as_before(
    dated_systems, method, shape, name, period, household, tree_name
):
    """With the switch off at a call's start, each hook answers it as the
    method it wraps does (core's, or for ``_calculate`` the compound-period
    rule's wrapper, as on main): the same array, or an exception of the same
    type and message. Each call shape is drawn with periods of every kind,
    each name that reads the switch and names of other types, for a
    household with a public amount or one with data-year inputs, with the
    switch off on every date or on in 1990 only, and each shape meets the
    pinned periods with it on in 1990 only, where the hooks read the call.
    That tree is off at every drawn period's start and changes value only on
    January 1, so nothing is refused; the hooks' own errors with the switch
    off at a call's start go to core, so only core's answer can come back.
    The statistics count, for each shape, the trees, the kinds of name and
    period drawn, core's answers, and whether the hooks' checks ran for the
    name asked; the wrapped method's own calculations pass back through the
    hooks, so it is not hook-free (the two-tree differential compares
    against a tree without them)."""
    import policyengine_us.tools.social_security_inputs as hooks

    call = CALLS[method, shape]
    hooked = stage1_hook(method)
    people = PUBLIC_2029 if household == "public amount" else record()
    system = tree(dated_systems, tree_name)
    before = answer(
        lambda simulation: call(hooked.__wrapped__, simulation, name, period),
        people,
        system,
    )
    # Only the statistics read the hooks' shared check; the property needs no
    # name from the hook module.
    checked = getattr(hooks, "_check_or_pass", None)
    asked = []

    def check(simulation, checked_name, checked_period):
        asked.append(checked_name == name)
        return checked(simulation, checked_name, checked_period)

    if checked is not None:
        hooks._check_or_pass = check
    try:
        after = answer(
            lambda simulation: call(hooked, simulation, name, period), people, system
        )
    finally:
        if checked is not None:
            hooks._check_or_pass = checked
    reader = any(name == known for known in SWITCH_READERS)
    event(f"tree: the switch {tree_name}")
    event(f"name: {type(name).__name__}{', a switch reader' if reader else ''}")
    event(f"period: {kind(period)}")
    event(f"answer: {'an array' if before[0] == 'array' else before[0].__name__}")
    if checked is not None:
        event(f"hook checks: {'ran' if any(asked) else 'not run'} for the name asked")
    assert after == before


@pytest.mark.parametrize(
    "read", ("switch_change_after_january_1", "projection_on_at_start")
)
@pytest.mark.parametrize("method", ("_calculate", "calculate_divide", "calculate_add"))
def test_an_error_in_the_hooks_own_read_reaches_core_only_with_the_switch_off(
    switched_system, dated_systems, monkeypatch, read, method
):
    """Each of the hook's reads of the switch made to fail. With the switch
    off on every date, which the hook reads before any other, and with it
    off in 2028 before it turns on July 1, 2029, core answers a request for
    2028 as without the hook; with the switch on, the error leaves. The
    PIA-ratio factor, which reads the switch but is not watched, reads the
    switch's value at the start only when the date scan fails.
    ``_calculate`` is given a built period, as ``calculate`` passes it:
    core's method takes no other."""
    import policyengine_us.tools.social_security_inputs as hooks
    from policyengine_us import Simulation

    def fails(*args, **kwargs):
        raise RuntimeError("the hook's own read")

    monkeypatch.setattr(hooks, read, fails)
    hooked = stage1_hook(method)

    def request(year):
        return {
            "_calculate": core_period(year),
            "calculate_divide": f"{year}-07",
        }.get(method, year)

    period = request(2029)
    names = [PREFIX]
    if read == "switch_change_after_january_1":
        names.append("social_security_retirement_pia_ratio_factor")
    for name in names:
        for system, year in ((None, 2029), (dated_systems["turns on July 1"], 2028)):
            before = answer(
                lambda simulation: hooked.__wrapped__(simulation, name, request(year)),
                system=system,
            )
            assert before[0] == "array"
            assert (
                answer(
                    lambda simulation: hooked(simulation, name, request(year)),
                    system=system,
                )
                == before
            )
        simulation = Simulation(
            situation=situation(record()), tax_benefit_system=switched_system
        )
        try:
            with pytest.raises(RuntimeError, match="the hook's own read"):
                hooked(simulation, name, period)
        finally:
            del simulation
            gc.collect()


# A request for 2028 and 2029, with the switch off in 2028 and on from
# January 1, 2029: a record aged 70 in both years, in both forms.
SPANNING = record(
    age={2028: 70, 2029: 70},
    social_security_retirement_reported={2024: 20_000},
)


def test_a_request_for_two_years_from_a_year_the_switch_is_off(dated_systems):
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

    on = dated_systems["turns on January 1"]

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
