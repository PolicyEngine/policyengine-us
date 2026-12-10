"""The data-year projection's input contract, one case per row.

With the switch on, every shape the contract in
policyengine_us/tools/social_security/data_year_projection.py accepts runs,
and every shape it refuses raises ``Stage1InputError``: one case per row
and per name on its absent list, plus the per-record rules. With the switch
off, stored data-year inputs are checked only where they are stored. YAML
cases cannot expect an error, and the dataset rows need datasets. Each
simulation is released after its case; the switched system is built once
for the module.
"""

import gc

import numpy as np
import pandas as pd
import pytest

from policyengine_us.tools.social_security.data_year_projection import (
    ABSENT,
    CALENDAR_INPUTS,
    Stage1InputError,
)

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
