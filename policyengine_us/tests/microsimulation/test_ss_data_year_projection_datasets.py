"""Data-year projection of reported retirement benefits on datasets.

Dataset compatibility for the projection, which household situations and
YAML cases cannot reach:

- The same records, among them one aged 61 that Stage 1 does not cover and
  that grows by the average retired-worker benefit, give the same amounts on
  every route into the model: a household situation, a dataset extended from its data year, a year file
  for the scoring year that holds only the data-year inputs, a multi-year
  dataset whose years share one schema (as an annual-family loader requires:
  the same columns and IDs every year, the reweighting marker false in the
  base year, both retirement forms in every year, the public amount as its
  reported input), and a multi-year dataset whose year frames differ in
  columns, which the engine accepts. Each is checked against amounts from an
  independent calculation. Extension carries the data-year amount unchanged,
  and a dataset that holds the data year pays its public amount with the
  switch off. After the scoring year is calculated, a request for a year
  from January 15, which core reads from the calendar year's key, returns
  the same amounts.
- With the switch off and no data-year inputs, a dataset may store a final
  override of the public amount, until a reform applied after loading turns
  the switch on: then the override raises when requested in any form core
  reads it from (twelve months from January, or a year from January 15),
  and one for twelve months from July raises once the switch is on in the
  next year. An abolition is judged on the requested period's start day, as
  core judges it. A reported amount set after loading a dataset whose public
  amounts moved to their source is no final override.
- A dataset whose stored ages advance from the data year projects each
  record from its data-year age, keeping its cohort.
- A dataset that would project a household's records, or grow one Stage 1
  does not cover, into a year that household does not mark reweighted, or into a period that is not a
  calendar year, that stores a Stage 1 output, that
  stores a final override of the public amount beside data-year inputs or
  with the switch on in any year it touches (the public amount beside its
  reported twin, the public amount set after loading, or the retirement
  base), including a switch that a reform turns on after loading and a
  public amount and its reported twin stored for two years, which core
  keeps under that period's own key, that
  stores a data year but no data-year amount for the scoring year or an
  earlier one, whose stored ages contradict the data-year age, whose year
  files disagree about a record's data year, data-year amount or data-year
  age, or that carries a calendar year from the data year into a later one,
  fails rather than paying a wrong amount.

Each simulation is released after its assertions; the switched system is
built once for the module.
"""

import gc

import numpy as np
import pandas as pd
import pytest

from policyengine_us.tools.social_security.data_year_projection import (
    PROJECTION_OUTPUTS,
)

AGES = [62, 70, 85]
# Independent calculation (the formulas in the header of
# tests/policy/baseline/gov/ssa/ss/social_security_retirement_projected.yaml)
# for a 20,000 benefit in 2024 at a fixed age, projected to 2026.
EXPECTED_2026 = [21_900.25, 21_549.22, 21_884.68]
GROUP_ENTITIES = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
PREFIX = "social_security_retirement"
DATA_YEAR_COLUMNS = {
    "social_security_retirement_data_year": [2024] * len(AGES),
    "social_security_retirement_data_year_reported": [20_000.0] * len(AGES),
}
PUBLIC = {"social_security_retirement": [20_000.0] * len(AGES)}
REPORTED = {"social_security_retirement_reported": [20_000.0] * len(AGES)}
# The route test adds a record aged 61, which Stage 1 does not cover: it grows
# by the average retired-worker benefit, 20,000 x 2,071.30 / 1,905.31 (SSA's
# December 2025 over December 2023 averages) into 2026.
ROUTE_AGES = [*AGES, 61]
ROUTE_EXPECTED_2026 = [*EXPECTED_2026, 21_742.39]
ROUTE_DATA_YEAR_COLUMNS = {
    "social_security_retirement_data_year": [2024] * len(ROUTE_AGES),
    "social_security_retirement_data_year_reported": [20_000.0] * len(ROUTE_AGES),
}
ROUTE_PUBLIC = {"social_security_retirement": [20_000.0] * len(ROUTE_AGES)}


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
    """One system with the switch on, shared by this module's simulations.
    Each simulation keeps private state and copy-on-write parameters."""
    from policyengine_us.system import CountryTaxBenefitSystem, system

    if system.can_derive_reform_systems():
        return system.derive_reform_system(switch_on())
    return CountryTaxBenefitSystem(reform=switch_on())


def test_a_dataset_whose_ages_advance_projects_from_its_data_year_ages(
    switched_system,
):
    """Each record keeps its cohort, so only the COLAs effective in December
    2024 and 2025 move it: 20,000 x 1.025 x 1.028."""
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset

    data_year_age = {"social_security_retirement_data_year_age": AGES}
    sim = Microsimulation(
        dataset=USMultiYearDataset(
            datasets=[
                single_year(
                    year,
                    {**PUBLIC, **DATA_YEAR_COLUMNS, **data_year_age},
                    reweighted=year > 2024,
                    ages=[age + year - 2024 for age in AGES],
                )
                for year in (2024, 2025, 2026)
            ]
        ),
        tax_benefit_system=switched_system,
    )
    assert all(values(sim, "social_security_retirement_projected_from_data_year", 2026))
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [21_074.00] * len(AGES), abs=0.01
    )
    del sim
    gc.collect()


def single_year(year, person_columns, reweighted=None, ages=AGES):
    """One year of the three records. ``reweighted`` adds the reweighting
    marker column with that value, or one value per household; None leaves
    the column out."""
    from policyengine_us.data import USSingleYearDataset

    ids = list(range(1, len(ages) + 1))
    household = {"household_id": ids, "household_weight": 1.0}
    if reweighted is not None:
        household["projected_year_reweighted"] = reweighted
    return USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": ids,
                "age": list(ages),
                **{f"person_{entity}_id": ids for entity in GROUP_ENTITIES},
                **person_columns,
            }
        ),
        household=pd.DataFrame(household),
        **{
            entity: pd.DataFrame({f"{entity}_id": ids}) for entity in GROUP_ENTITIES[1:]
        },
        time_period=year,
    )


def load_like_policyengine_py(dataset, **kwargs):
    """Load ``dataset`` in the order policyengine.py's US model does from
    version 6.19.0 (``src/policyengine/tax_benefit_models/us/model.py``): a
    simulation built from ``situation={}``, marked as over a dataset, its
    populations built from the person table's group IDs, then each table's
    columns set with ``set_input`` for the dataset's year. Its input
    validation and SPM steps are left out."""
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    from policyengine_us import Microsimulation

    class InputMicrosimulation(Microsimulation):
        default_dataset = None

    year = int(dataset.time_period)
    sim = InputMicrosimulation(situation={}, default_input_period=year, **kwargs)
    sim.is_over_dataset = True
    builder = SimulationBuilder()
    builder.populations = sim.tax_benefit_system.instantiate_entities()
    person = dataset.person
    builder.declare_person_entity("person", person["person_id"].values)
    for entity in GROUP_ENTITIES:
        builder.declare_entity(entity, np.unique(person[f"person_{entity}_id"]))
    for entity in GROUP_ENTITIES:
        builder.join_with_persons(
            builder.populations[entity],
            person[f"person_{entity}_id"].values,
            np.array(["member"] * len(person)),
        )
    sim.build_from_populations(builder.populations)
    for entity in ("person", *GROUP_ENTITIES):
        table = getattr(dataset, entity).set_index(f"{entity}_id", drop=False)
        table = table.loc[sim.populations[entity].ids]
        for column in table.columns:
            if column in sim.tax_benefit_system.variables:
                sim.set_input(column, year, table[column].values)
    return sim


SWITCH_DICT = {
    "gov.simulation.project_reported_social_security_retirement": {
        "2024-01-01.2100-12-31": True
    }
}


def values(sim, name, year):
    return np.asarray(sim.calculate(name, year))


def test_every_route_projects_the_same_amounts_from_the_data_year(switched_system):
    from policyengine_us import Microsimulation, Simulation
    from policyengine_us.data import USMultiYearDataset
    from policyengine_us.data.economic_assumptions import extend_single_year_dataset
    from policyengine_us.system import system

    assert (
        system.variables["social_security_retirement_data_year_reported"].uprating
        is None
    )

    # A dataset extended from 2024 that stores each record's public amount and
    # its data-year inputs. Extension uprates the public amount and carries
    # the data-year amount unchanged; the projection starts from the latter.
    extended = extend_single_year_dataset(
        single_year(2024, {**ROUTE_PUBLIC, **ROUTE_DATA_YEAR_COLUMNS}, ages=ROUTE_AGES),
        end_year=2026,
        system=system,
    )
    sim = Microsimulation(dataset=extended, tax_benefit_system=switched_system)
    # Extended years are not reweighted, so extension never marks them; the
    # test marks 2026 here, as a reweighted year file would.
    sim.set_input(
        "projected_year_reweighted", 2026, np.ones(len(ROUTE_AGES), dtype=bool)
    )
    assert list(values(sim, "social_security_retirement_data_year_reported", 2026)) == [
        20_000
    ] * len(ROUTE_AGES)
    assert values(sim, "social_security_retirement", 2024) == pytest.approx(
        [20_000] * len(ROUTE_AGES), abs=0.01
    )
    assert list(
        values(sim, "social_security_retirement_projected_from_data_year", 2026)
    ) == [True] * len(AGES) + [False]
    assert list(
        values(sim, "social_security_retirement_grown_from_data_year", 2026)
    ) == [False] * len(AGES) + [True]
    # The public amount moved with per-capita growth, so a projection that
    # started from it would not match the independent values.
    reported_2026 = values(sim, "social_security_retirement_reported", 2026)
    assert all(reported_2026 > 20_000 + 1)
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        ROUTE_EXPECTED_2026, abs=0.01
    )
    del sim
    gc.collect()

    # A year file for 2026 holds no input for earlier years, so it carries
    # only the data-year inputs.
    sim = Microsimulation(
        dataset=single_year(
            2026, ROUTE_DATA_YEAR_COLUMNS, reweighted=True, ages=ROUTE_AGES
        ),
        tax_benefit_system=switched_system,
        dataset_end_year=2026,
    )
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        ROUTE_EXPECTED_2026, abs=0.01
    )
    # Core reads a year from January 15 from the calendar year's key, and
    # judges it as 2026: once 2026 is calculated it returns 2026's amounts
    # (core refuses to cache a result for that period itself). Unweighted:
    # weights are read for the period as requested.
    alias = sim.calculate(
        "social_security_retirement", "year:2026-01-15", use_weights=False
    )
    assert np.asarray(alias) == pytest.approx(ROUTE_EXPECTED_2026, abs=0.01)
    del sim
    gc.collect()

    # The same records as a household situation.
    sim = Simulation(
        situation={
            "people": {
                f"p{i}": {
                    "age": {2026: age},
                    "social_security_retirement_data_year": {2026: 2024},
                    "social_security_retirement_data_year_reported": {2026: 20_000},
                }
                for i, age in enumerate(ROUTE_AGES)
            },
            "households": {"h": {"members": [f"p{i}" for i in range(len(ROUTE_AGES))]}},
        },
        tax_benefit_system=switched_system,
    )
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        ROUTE_EXPECTED_2026, abs=0.01
    )
    del sim
    gc.collect()

    # A multi-year dataset whose years share one schema, as an annual-family
    # loader that builds the simulation from a USMultiYearDataset requires:
    # the marker false in the base year and true in the reweighted years, and
    # both retirement forms in every year. The public amount is stored as its
    # reported input, which also lets the base-year file load where each
    # column is set after the simulation is built: there a stored
    # social_security_retirement beside data-year inputs is a final override.
    def same_schema():
        return USMultiYearDataset(
            datasets=[
                single_year(
                    year,
                    {
                        "social_security_retirement_reported": [amount]
                        * len(ROUTE_AGES),
                        **ROUTE_DATA_YEAR_COLUMNS,
                    },
                    reweighted=year > 2024,
                    ages=ROUTE_AGES,
                )
                for year, amount in (
                    (2024, 20_000.0),
                    (2025, 21_000.0),
                    (2026, 22_000.0),
                )
            ]
        )

    # A multi-year dataset whose later year frames hold only the data-year
    # inputs and the marker. policyengine.py's loader would refuse it; the
    # engine accepts it.
    def sparse():
        return USMultiYearDataset(
            datasets=[
                single_year(
                    2024,
                    {**ROUTE_PUBLIC, **ROUTE_DATA_YEAR_COLUMNS},
                    ages=ROUTE_AGES,
                ),
                single_year(
                    2025, ROUTE_DATA_YEAR_COLUMNS, reweighted=True, ages=ROUTE_AGES
                ),
                single_year(
                    2026, ROUTE_DATA_YEAR_COLUMNS, reweighted=True, ages=ROUTE_AGES
                ),
            ]
        )

    for dataset in (same_schema, sparse):
        sim = Microsimulation(dataset=dataset(), tax_benefit_system=switched_system)
        assert values(sim, "social_security_retirement", 2026) == pytest.approx(
            ROUTE_EXPECTED_2026, abs=0.01
        ), dataset.__name__
        del sim
        gc.collect()
    # Both hold the data year, so with the switch off each pays its public
    # amount rather than raising: the same-schema dataset its 2026 amount, the
    # sparse one its 2024 amount grown as extension grows it.
    sim = Microsimulation(dataset=same_schema())
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [22_000] * len(ROUTE_AGES), abs=0.01
    )
    del sim
    gc.collect()
    sim = Microsimulation(dataset=sparse())
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        reported_2026, abs=0.01
    )
    del sim
    gc.collect()


def test_a_grown_record_needs_the_reweighting_marker(switched_system):
    """A record Stage 1 does not cover grows from an earlier data year by the
    average retired-worker benefit. On a dataset that does not mark the
    scoring year reweighted it raises, as a projected record does."""
    from policyengine_us import Microsimulation

    columns = {
        "social_security_retirement_data_year": [2024],
        "social_security_retirement_data_year_reported": [20_000.0],
    }
    sim = Microsimulation(
        dataset=single_year(2026, columns, reweighted=False, ages=[61]),
        tax_benefit_system=switched_system,
        dataset_end_year=2026,
    )
    with pytest.raises(ValueError, match="would be projected or grown from an"):
        sim.calculate("social_security_retirement", 2026)
    del sim
    gc.collect()


SWITCHED_OVERRIDE = (
    "while gov.simulation.project_reported_social_security_retirement is on"
)


def assert_rejected_once_switched(sim, stored, other_periods=()):
    """Core keeps a dataset's inputs through a reform applied after loading,
    so the stored override is checked again before it pays: requested for
    2026 in any form core reads from the 2026 input (twelve months from
    January, or a year from January 15), for any ``other_periods`` it is
    stored for, and, for a stored base, through the public amount."""
    sim.apply_reform(switch_on())
    for period in (2026, "month:2026-01:12", "year:2026-01-15", *other_periods):
        with pytest.raises(ValueError, match=SWITCHED_OVERRIDE):
            sim.calculate(stored, period)
    if stored != PREFIX:
        with pytest.raises(ValueError, match=SWITCHED_OVERRIDE):
            sim.calculate(PREFIX, 2026)


def test_switch_off_datasets_may_store_a_final_override():
    """With the switch off and no data-year inputs, each form of final
    override loads and pays its amount: the public amount beside its
    reported twin, the public amount set after loading, and the retirement
    base, also one for the twelve months from July 2023. The pair and the
    base stop paying once a reform applied after loading turns the switch
    on, from 2024: requested for 2026 in another form that reads the 2026
    input, and the base set for the twelve months from July 2023 stops
    paying because it reaches 2024. Core reads an abolition on the
    requested period's start day, and so does the check: a base abolished
    from January 1 to 9, 2026 pays core's default for 2026 and raises for
    the year from January 15, for which core would pay the stored value;
    abolished from January 15 instead, it raises for 2026 and pays the
    default for the year from January 15."""
    from policyengine_core.reforms import Reform

    from policyengine_us import Microsimulation

    year_file = dict(dataset_end_year=2026)
    sim = Microsimulation(
        dataset=single_year(
            2026,
            {**PUBLIC, "social_security_retirement_reported": [9_000.0] * len(AGES)},
        ),
        **year_file,
    )
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [20_000] * len(AGES), abs=0.01
    )
    assert_rejected_once_switched(sim, PREFIX)
    del sim
    gc.collect()
    sim = Microsimulation(dataset=single_year(2026, {}), **year_file)
    sim.set_input("social_security_retirement", 2026, np.array(PUBLIC[PREFIX]))
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [20_000] * len(AGES), abs=0.01
    )
    del sim
    gc.collect()
    sim = Microsimulation(
        dataset=single_year(
            2026, {"social_security_retirement_base": [20_000.0] * len(AGES)}
        ),
        **year_file,
    )
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [20_000] * len(AGES), abs=0.01
    )
    rolling = "year:2023-07"
    sim.set_input(
        "social_security_retirement_base", rolling, np.array([20_000.0] * len(AGES))
    )
    # Unweighted: the dataset holds no weights for a period before 2026.
    paid = sim.calculate("social_security_retirement_base", rolling, use_weights=False)
    assert np.asarray(paid) == pytest.approx([20_000] * len(AGES), abs=0.01)
    assert_rejected_once_switched(sim, "social_security_retirement_base", (rolling,))
    # Core reads an abolition on the requested period's start day: abolished
    # from January 1 to 9, the base pays core's default for 2026, which the
    # check lets through, and its stored value for the year from January 15,
    # which the check refuses with the switch on.
    sim.apply_reform(
        Reform.from_dict(
            {
                "gov.abolitions.social_security_retirement_base": {
                    "2026-01-01.2026-01-09": True
                }
            },
            country_id="us",
        )
    )
    abolished = sim.calculate(
        "social_security_retirement_base", 2026, use_weights=False
    )
    assert np.asarray(abolished) == pytest.approx([0] * len(AGES))
    with pytest.raises(ValueError, match=SWITCHED_OVERRIDE):
        sim.calculate(
            "social_security_retirement_base", "year:2026-01-15", use_weights=False
        )
    # The reverse window: abolished from January 15 only, the year from
    # January 15 pays core's default and the calendar year is refused.
    sim.apply_reform(
        Reform.from_dict(
            {
                "gov.abolitions.social_security_retirement_base": {
                    "2026-01-01.2026-01-14": False,
                    "2026-01-15.2026-12-31": True,
                }
            },
            country_id="us",
        )
    )
    late = sim.calculate(
        "social_security_retirement_base", "year:2026-01-15", use_weights=False
    )
    assert np.asarray(late) == pytest.approx([0] * len(AGES))
    with pytest.raises(ValueError, match=SWITCHED_OVERRIDE):
        sim.calculate("social_security_retirement_base", 2026, use_weights=False)
    del sim
    gc.collect()


def test_a_reported_amount_set_after_loading_is_no_final_override():
    """Extension stores each year's public amount, which moves to its source
    as the dataset loads. A reported amount set afterwards, beside the
    data-year inputs, overrides the reported input and pays it."""
    from policyengine_us import Microsimulation
    from policyengine_us.data.economic_assumptions import extend_single_year_dataset
    from policyengine_us.system import system

    sim = Microsimulation(
        dataset=extend_single_year_dataset(
            single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}),
            end_year=2026,
            system=system,
        )
    )
    sim.set_input(
        "social_security_retirement_reported", 2025, np.array([20_500.0] * len(AGES))
    )
    assert values(sim, "social_security_retirement", 2025) == pytest.approx(
        [20_500] * len(AGES), abs=0.01
    )
    del sim
    gc.collect()


NO_AMOUNT_BY_2026 = (
    "no social_security_retirement_data_year_reported for 2026 or an earlier year"
)
HELD_YEARS_DIFFER = "differs from the same record's in another year the dataset"


def build(case, switched_system):
    """The dataset simulation for one fail-closed case."""
    from policyengine_us import Microsimulation
    from policyengine_us.data import USMultiYearDataset

    switched = dict(tax_benefit_system=switched_system)
    if case == "one_household_not_reweighted":
        # Households 1 and 3 are marked reweighted for 2026 and household 2
        # is not: one household's marker does not excuse another's records.
        return Microsimulation(
            dataset=single_year(
                2026, DATA_YEAR_COLUMNS, reweighted=[True, False, True]
            ),
            dataset_end_year=2026,
            **switched,
        )
    if case == "marker_carried_by_extension":
        return Microsimulation(
            dataset=single_year(2026, DATA_YEAR_COLUMNS, reweighted=True),
            dataset_end_year=2027,
            **switched,
        )
    if case in (
        "marker_past_last_year",
        "marker_for_a_rolling_year",
        "rolling_scoring_period_with_its_own_marker",
    ):
        sim = Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}, False),
                    single_year(2025, {**PUBLIC, **DATA_YEAR_COLUMNS}, True),
                ]
            ),
            **switched,
        )
        if case == "marker_for_a_rolling_year":
            # A marker for the twelve months from July 2026 is no input for
            # calendar 2026, which reads the 2025 marker carried forward.
            sim.set_input(
                "projected_year_reweighted",
                "year:2026-07",
                np.zeros(len(AGES), dtype=bool),
            )
        if case == "rolling_scoring_period_with_its_own_marker":
            # A true marker for the twelve months from July 2026, scored for
            # that period itself: no calendar year's input declares it
            # reweighted, and its inputs are 2025's, carried forward.
            sim.set_input(
                "projected_year_reweighted",
                "year:2026-07",
                np.ones(len(AGES), dtype=bool),
            )
        return sim
    if case == "public_amount_in_a_year_file":
        return Microsimulation(
            dataset=single_year(2026, PUBLIC, reweighted=True),
            dataset_end_year=2026,
            **switched,
        )
    if case == "final_override_beside_data_year":
        # Switch off, so only the data-year inputs make the pair raise.
        return Microsimulation(
            dataset=single_year(
                2026, {**PUBLIC, **REPORTED, **DATA_YEAR_COLUMNS}, reweighted=True
            ),
            dataset_end_year=2026,
        )
    if case == "final_override_in_a_later_year":
        # Data-year inputs only in 2024, which core carries forward; the
        # pair only in 2026, where it would pay without the checks.
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}, False),
                    single_year(2025, PUBLIC, True),
                    single_year(2026, {**PUBLIC, **REPORTED}, True),
                ]
            ),
            **switched,
        )
    if case == "final_override_with_the_switch_on":
        return Microsimulation(
            dataset=single_year(2026, {**PUBLIC, **REPORTED}, reweighted=True),
            dataset_end_year=2026,
            **switched,
        )
    if case == "final_override_with_a_supplied_system_and_reform":
        # Core loads into an unreformed copy of the supplied system and
        # applies the reform after loading.
        from policyengine_us.system import system

        return Microsimulation(
            dataset=single_year(2026, {**PUBLIC, **REPORTED}, reweighted=True),
            dataset_end_year=2026,
            tax_benefit_system=system,
            reform=switch_on(),
        )
    if case == "multi_year_override_reaching_a_switched_year":
        # The switch is off in 2023 and on from 2024: a base for 2023 and
        # 2024 is an override in a year with the switch on.
        sim = Microsimulation(
            dataset=single_year(2023, {}), dataset_end_year=2023, **switched
        )
        sim.set_input(
            "social_security_retirement_base",
            "year:2023:2",
            np.array([20_000.0] * len(AGES)),
        )
        return sim
    if case == "override_for_months_reaching_a_switched_year":
        # The same for 24 months from January 2023, which core would split
        # into 2023 and 2024 inputs: the store raises, since 2023 alone, with
        # the switch off, would pay it.
        sim = Microsimulation(
            dataset=single_year(2023, {}), dataset_end_year=2023, **switched
        )
        sim.set_input(
            "social_security_retirement_base",
            "month:2023-01:24",
            np.array([20_000.0] * len(AGES)),
        )
        return sim
    if case == "public_amount_set_after_loading":
        # As policyengine.py loads a dataset: each column set after the
        # simulation is built, where the public amount stays a final override.
        sim = Microsimulation(
            dataset=single_year(2026, DATA_YEAR_COLUMNS, reweighted=True),
            dataset_end_year=2026,
            **switched,
        )
        sim.set_input("social_security_retirement", 2026, np.array(PUBLIC[PREFIX]))
        return sim
    if case == "public_amount_through_the_policyengine_py_loader":
        # The public amount is set like every other column, after the data
        # year columns, so it is a final override beside them and raises as
        # it is stored.
        return load_like_policyengine_py(
            single_year(2026, {**DATA_YEAR_COLUMNS, **PUBLIC}, reweighted=True),
            reform=SWITCH_DICT,
        )
    if case == "unmarked_year_through_the_policyengine_py_loader":
        return load_like_policyengine_py(
            single_year(2026, DATA_YEAR_COLUMNS), reform=SWITCH_DICT
        )
    if case == "data_year_without_an_amount_column":
        return Microsimulation(
            dataset=single_year(
                2026,
                {
                    **PUBLIC,
                    "social_security_retirement_data_year": [2024] * len(AGES),
                },
                reweighted=True,
            ),
            dataset_end_year=2026,
            **switched,
        )
    if case == "amount_carried_from_before_its_data_year":
        # The 2024 file reports 20,000 for data year 2024. The 2026 file
        # gives data year 2025 and no amount, and there is no 2025 file, so
        # core carries the 2024 amount into 2026 as the 2025 amount.
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(2024, DATA_YEAR_COLUMNS, reweighted=False),
                    single_year(
                        2026,
                        {"social_security_retirement_data_year": [2025] * len(AGES)},
                        reweighted=True,
                    ),
                ]
            ),
            **switched,
        )
    if case == "amount_column_first_stored_after_the_scoring_year":
        # The data year is stored from 2026, the amount only from 2027. Core
        # does not carry a later input back, so 2026 would read a zero amount
        # and keep every record on the reported route.
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(
                        2026,
                        {
                            **PUBLIC,
                            "social_security_retirement_data_year": [2024] * len(AGES),
                        },
                        reweighted=True,
                    ),
                    single_year(2027, {**PUBLIC, **DATA_YEAR_COLUMNS}, True),
                ]
            ),
            **switched,
        )
    # Two year files that disagree about one past report, without a file for
    # the data year: each file passes on its own. Both forms are left out, so
    # each record is projected and nothing else raises first.
    if case == "data_year_age_differs_between_held_years":
        # Ages 64 and up, so every record is covered. The 2026 file gives
        # ages two years below those in 2026; the 2027 file gives the 2027
        # ages themselves, another cohort for the same 2024 amount.
        later_ages = [64, 70, 85]
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(
                        year,
                        {
                            **DATA_YEAR_COLUMNS,
                            "social_security_retirement_data_year_age": ages_then,
                        },
                        reweighted=True,
                        ages=later_ages,
                    )
                    for year, ages_then in (
                        (2026, [age - 2 for age in later_ages]),
                        (2027, later_ages),
                    )
                ]
            ),
            **switched,
        )
    if case in (
        "data_year_amount_differs_between_held_years",
        "data_year_differs_between_held_years",
    ):
        later = {
            "data_year_amount_differs_between_held_years": {
                "social_security_retirement_data_year_reported": [25_000.0] * len(AGES)
            },
            "data_year_differs_between_held_years": {
                "social_security_retirement_data_year": [2025] * len(AGES)
            },
        }[case]
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(2026, DATA_YEAR_COLUMNS, reweighted=True),
                    single_year(2027, {**DATA_YEAR_COLUMNS, **later}, reweighted=True),
                ]
            ),
            **switched,
        )
    if case == "stored_age_outside_the_data_year_range":
        # The 2025 ages run a year past the 2026 ages.
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(
                        year,
                        {
                            **PUBLIC,
                            **DATA_YEAR_COLUMNS,
                            "social_security_retirement_data_year_age": AGES,
                        },
                        reweighted=year > 2024,
                        ages=[age + shift for age in AGES],
                    )
                    for year, shift in ((2024, 0), (2025, 3), (2026, 2))
                ]
            ),
            **switched,
        )
    if case == "ages_advance_without_a_data_year_age":
        return Microsimulation(
            dataset=USMultiYearDataset(
                datasets=[
                    single_year(
                        year,
                        {**PUBLIC, **DATA_YEAR_COLUMNS},
                        reweighted=year > 2024,
                        ages=[age + year - 2024 for age in AGES],
                    )
                    for year in (2024, 2025, 2026)
                ]
            ),
            **switched,
        )
    # Extension carries each calendar-year input from 2024 into 2026, where
    # the fixed-age records stand in for a later cohort.
    carried = {
        "carried_birth_year": {"birth_year": [2024 - age for age in AGES]},
        "carried_entitlement_year": {
            "social_security_retirement_entitlement_year": [2016] * len(AGES)
        },
        "carried_eligibility_year": {
            "social_security_retirement_worker_eligibility_year": [2016] * len(AGES)
        },
    }[case]
    return Microsimulation(
        dataset=single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS, **carried}),
        dataset_end_year=2026,
    )


@pytest.mark.parametrize(
    "case, year, message",
    [
        (
            "one_household_not_reweighted",
            2026,
            r"^1 records would be projected .*does not declare 2026 reweighted",
        ),
        ("marker_carried_by_extension", 2027, "does not declare 2027 reweighted"),
        ("marker_past_last_year", 2026, "does not declare 2026 reweighted"),
        ("marker_for_a_rolling_year", 2026, "does not declare 2026 reweighted"),
        (
            "rolling_scoring_period_with_its_own_marker",
            "year:2026-07",
            r"would be projected .* into year:2026-07 \(from 2026-07-01\), "
            "which is not a calendar year",
        ),
        (
            "public_amount_in_a_year_file",
            2026,
            "covers but no social_security_retirement_data_year",
        ),
        ("final_override_beside_data_year", 2026, "beside data-year inputs"),
        ("final_override_in_a_later_year", 2026, "beside data-year inputs"),
        (
            "final_override_with_the_switch_on",
            2026,
            "while gov.simulation.project_reported_social_security_retirement",
        ),
        ("public_amount_set_after_loading", 2026, "beside data-year inputs"),
        (
            "public_amount_through_the_policyengine_py_loader",
            2026,
            "beside data-year inputs",
        ),
        (
            "unmarked_year_through_the_policyengine_py_loader",
            2026,
            r"^3 records would be projected .*does not declare 2026 reweighted",
        ),
        (
            "final_override_with_a_supplied_system_and_reform",
            2026,
            SWITCHED_OVERRIDE,
        ),
        ("multi_year_override_reaching_a_switched_year", 2023, SWITCHED_OVERRIDE),
        ("override_for_months_reaching_a_switched_year", 2023, SWITCHED_OVERRIDE),
        (
            "data_year_without_an_amount_column",
            2026,
            NO_AMOUNT_BY_2026,
        ),
        (
            "amount_column_first_stored_after_the_scoring_year",
            2026,
            NO_AMOUNT_BY_2026,
        ),
        (
            "amount_carried_from_before_its_data_year",
            2026,
            "which core carries forward",
        ),
        ("data_year_age_differs_between_held_years", 2026, HELD_YEARS_DIFFER),
        ("data_year_amount_differs_between_held_years", 2027, HELD_YEARS_DIFFER),
        ("data_year_differs_between_held_years", 2027, HELD_YEARS_DIFFER),
        (
            "ages_advance_without_a_data_year_age",
            2026,
            "age stored for a year from their Social Security retirement",
        ),
        (
            "stored_age_outside_the_data_year_range",
            2026,
            "age stored for a year from their Social Security retirement",
        ),
        ("carried_birth_year", 2026, "calendar-year input in 2026"),
        ("carried_entitlement_year", 2026, "calendar-year input in 2026"),
        ("carried_eligibility_year", 2026, "calendar-year input in 2026"),
    ],
)
def test_projected_year_datasets_fail_closed(case, year, message, switched_system):
    """With the switch on, a dataset that would project records from an
    earlier data year must declare the scoring year reweighted by an input
    for that year itself, in each such record's household: extension does
    not copy the marker into generated years, a value carried past a
    multi-year dataset's last year does not count, and nor does an input for
    a twelve-month period that starts in another month; a request for such a
    period, scored with its own true marker, raises too. A year file for t
    with a public amount Stage 1 covers and no data year raises. A dataset
    may not store a final override of the public amount in any year while it
    stores data-year inputs in any year, or with the switch on in any year
    the override touches, including a switch that the reform core applies
    after loading into a supplied system turns on: the public amount beside
    its reported twin as it loads, the public amount set after loading, or a
    retirement base for two years or for 24 months. A dataset loaded in the
    order policyengine.py's US model loads one is held to the same checks:
    its public amount is a final override, and an unmarked year raises. A
    dataset with a data
    year needs the
    data-year amount column for the scoring year or an earlier one, since
    core does not carry a later input back. A dataset whose stored ages
    advance must give each record's data-year age, and its stored ages must
    fit it. Every year a dataset holds from the data year on, later ones
    included, must give a record the same data year, data-year amount and
    data-year age: here two year files, each valid alone, disagree. Whatever
    the switch, a fixed-age record from an earlier data year must not carry a
    calendar year: here extension carries the base year's into 2026."""
    with pytest.raises(ValueError, match=message):
        sim = build(case, switched_system)
        sim.calculate("social_security_retirement", year)
    gc.collect()


def test_a_run_of_months_is_judged_by_the_years_core_stores_it_under(
    switched_system,
):
    """Core stores six months from March 2023 of a yearly amount under the
    year from March 2023, which reaches 2024, where the switch is on. The
    store raises as the dataset sets it, before anything is calculated, not
    only when that year is requested."""
    from policyengine_us import Microsimulation

    sim = Microsimulation(
        dataset=single_year(2023, {}),
        dataset_end_year=2023,
        tax_benefit_system=switched_system,
    )
    with pytest.raises(ValueError, match=SWITCHED_OVERRIDE):
        sim.set_input(
            "social_security_retirement_base",
            "month:2023-03:6",
            np.array([20_000.0] * len(AGES)),
        )
    del sim
    gc.collect()


@pytest.mark.parametrize("reported_first", (False, True))
def test_a_public_and_reported_pair_for_two_years_raises_as_it_loads(
    reported_first, switched_system
):
    """Core stores an input for two years of a yearly amount under that
    period's own key, with no set_input helper, so the public amount and its
    reported twin for 2023 and 2024 are a final override as the dataset
    loads. The switch is on in 2024, so whichever of the two is stored second
    raises, before anything is calculated."""
    from policyengine_us import Microsimulation

    pair = [f"{PREFIX}__year:2023:2", f"{PREFIX}_reported__year:2023:2"]
    if reported_first:
        pair.reverse()
    frame = pd.DataFrame(
        {
            "person_id": [1],
            **{f"person_{entity}_id": [1] for entity in GROUP_ENTITIES},
            **{f"{entity}_id": [1] for entity in GROUP_ENTITIES},
            **{column: [20_000.0] for column in pair},
        }
    )
    with pytest.raises(ValueError, match=SWITCHED_OVERRIDE):
        Microsimulation(
            dataset=frame,
            tax_benefit_system=switched_system,
            default_input_period=2023,
            default_calculation_period=2023,
        )
    gc.collect()


@pytest.mark.parametrize(
    "name", [*sorted(PROJECTION_OUTPUTS), "social_security_retirement_base"]
)
def test_a_dataset_may_not_store_a_projection_output(name, switched_system):
    """A stored Stage 1 output, or a stored retirement base, would replace
    the formula that projects and checks the record."""
    from policyengine_us import Microsimulation

    stored = [switched_system.variables[name].value_type(1)] * len(AGES)
    message = (
        "final override of social_security_retirement"
        if name.endswith("_base")
        else "an output of the Social Security"
    )
    with pytest.raises(ValueError, match=message):
        Microsimulation(
            dataset=single_year(
                2026, {**DATA_YEAR_COLUMNS, name: stored}, reweighted=True
            ),
            dataset_end_year=2026,
            tax_benefit_system=switched_system,
        )
    gc.collect()
