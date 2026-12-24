"""Data-year projection of reported retirement benefits on datasets.

The same records give the same amounts on every route into the model: a
household situation, a dataset extended from its data year, a year file for
the scoring year that holds only the data-year inputs, a multi-year dataset
whose years share one schema (as an annual-family loader requires: the same
columns and IDs every year, the reweighting marker 0 in the base year, both
retirement forms in every year, the public amount as its reported input),
and a multi-year dataset whose year frames differ in columns, which the
engine accepts. Each is checked against amounts from an independent
calculation. Extension carries the data-year amount unchanged, and with the
switch off a dataset that holds the data year pays its public amount. A
dataset whose stored ages advance from the data year projects each record
from its data-year age, keeping its cohort. The input contract's refusals
are in test_ss_stage1_contract.py.

Each simulation is released after its assertions. The switched system is
built once for the module and frozen out of the cycle collector with the
base system, so each release walks only what its simulation made.
"""

import gc

import numpy as np
import pandas as pd
import pytest

AGES = [62, 70, 85]
# Independent calculation (the formulas in the header of
# tests/policy/baseline/gov/ssa/ss/social_security_retirement_projected.yaml)
# for a 20,000 benefit in 2024 at a fixed age, projected to 2026.
EXPECTED_2026 = [21_900.25, 21_549.22, 21_884.68]
GROUP_ENTITIES = ("household", "tax_unit", "spm_unit", "family", "marital_unit")
DATA_YEAR_COLUMNS = {
    "social_security_retirement_data_year": [2024.0] * len(AGES),
    "social_security_retirement_data_year_reported": [20_000.0] * len(AGES),
}
PUBLIC = {"social_security_retirement": [20_000.0] * len(AGES)}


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


@pytest.fixture(scope="module", autouse=True)
def frozen_systems(switched_system):
    """Freeze what the module keeps and run the collector only where a case
    collects and after each case, so a collection walks only the objects a
    simulation made, not every parameter of both systems."""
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
                    reweighted=float(year > 2024),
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
        single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}),
        end_year=2026,
        system=system,
    )
    sim = Microsimulation(dataset=extended, tax_benefit_system=switched_system)
    # Extended years are not reweighted, so extension never marks them; the
    # test marks 2026 here, as a reweighted year file would.
    sim.set_input("projected_year_reweighted", 2026, np.ones(len(AGES)))
    # Extension carries the data year and the data-year amount bitwise into
    # every generated year.
    for name in DATA_YEAR_COLUMNS:
        holder = sim.get_holder(name)
        stored = holder.get_array(2024).tobytes()
        assert all(holder.get_array(year).tobytes() == stored for year in (2025, 2026))
    assert list(values(sim, "social_security_retirement_data_year_reported", 2026)) == [
        20_000
    ] * len(AGES)
    assert values(sim, "social_security_retirement", 2024) == pytest.approx(
        [20_000] * len(AGES), abs=0.01
    )
    assert all(values(sim, "social_security_retirement_projected_from_data_year", 2026))
    # The public amount moved with per-capita growth, so a projection that
    # started from it would not match the independent values.
    reported_2026 = values(sim, "social_security_retirement_reported", 2026)
    assert all(reported_2026 > 20_000 + 1)
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        EXPECTED_2026, abs=0.01
    )
    del sim
    gc.collect()

    # A year file for 2026 holds no input for earlier years, so it carries
    # only the data-year inputs.
    sim = Microsimulation(
        dataset=single_year(2026, DATA_YEAR_COLUMNS, reweighted=1.0),
        tax_benefit_system=switched_system,
        dataset_end_year=2026,
    )
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        EXPECTED_2026, abs=0.01
    )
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
                for i, age in enumerate(AGES)
            },
            "households": {"h": {"members": [f"p{i}" for i in range(len(AGES))]}},
        },
        tax_benefit_system=switched_system,
    )
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        EXPECTED_2026, abs=0.01
    )
    del sim
    gc.collect()

    # A multi-year dataset whose years share one schema, as an annual-family
    # loader that builds the simulation from a USMultiYearDataset requires:
    # the marker 0 in the base year and 1 in the reweighted years, and both
    # retirement forms in every year, the public amount as its reported input.
    def same_schema():
        return USMultiYearDataset(
            datasets=[
                single_year(
                    year,
                    {
                        "social_security_retirement_reported": [amount] * len(AGES),
                        **DATA_YEAR_COLUMNS,
                    },
                    reweighted=float(year > 2024),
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
                single_year(2024, {**PUBLIC, **DATA_YEAR_COLUMNS}),
                single_year(2025, DATA_YEAR_COLUMNS, reweighted=1.0),
                single_year(2026, DATA_YEAR_COLUMNS, reweighted=1.0),
            ]
        )

    for dataset in (same_schema, sparse):
        sim = Microsimulation(dataset=dataset(), tax_benefit_system=switched_system)
        assert values(sim, "social_security_retirement", 2026) == pytest.approx(
            EXPECTED_2026, abs=0.01
        ), dataset.__name__
        del sim
        gc.collect()
    # Both hold the data year, so with the switch off each pays its public
    # amount rather than raising: the same-schema dataset its 2026 amount, the
    # sparse one its 2024 amount grown as extension grows it.
    sim = Microsimulation(dataset=same_schema())
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [22_000] * len(AGES), abs=0.01
    )
    del sim
    gc.collect()
    sim = Microsimulation(dataset=sparse())
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        reported_2026, abs=0.01
    )
    del sim
    gc.collect()


def test_growth_pays_the_same_amount_in_both_forms_on_a_dataset(switched_system):
    """The first record has no public amount. The second has $22,000 in t.
    Neither uses CBO's projection for December 2025, which SSA reports."""
    from policyengine_us import Microsimulation

    columns = {
        **DATA_YEAR_COLUMNS,
        "social_security_retirement": [0.0, 22_000.0, 22_000.0],
    }
    sim = Microsimulation(
        dataset=single_year(2026, columns, reweighted=1.0, ages=[61, 61, 70]),
        tax_benefit_system=switched_system,
        dataset_end_year=2026,
    )
    grown = 20_000 * 2_071.30 / 1_905.31
    assert list(values(sim, "social_security_retirement_reported", 2026)) == [
        0,
        22_000,
        22_000,
    ]
    flag = values(sim, "social_security_retirement_grown_from_data_year", 2026)
    assert list(flag) == [True, True, False]
    assert values(sim, "social_security_retirement", 2026) == pytest.approx(
        [grown, grown, EXPECTED_2026[1]], abs=0.01
    )
