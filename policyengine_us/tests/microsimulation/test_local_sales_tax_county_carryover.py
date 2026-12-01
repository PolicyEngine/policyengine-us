"""Sales tax geography must recognize counties carried into dataset years."""

import numpy as np
import pandas as pd
import pytest
from policyengine_core.data import Dataset
from policyengine_core.periods import period as as_period

from policyengine_us import Simulation
from policyengine_us.tests.microsimulation.test_county_branch_reuse import (
    COUNTY_FIPS,
    DATASET_YEAR,
    EXPECTED,
)
from policyengine_us.tools.local_sales_tax_geography import _supplied_input
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)

MOVED_COUNTIES = [
    "BALTIMORE_COUNTY_MD",
    "QUEENS_COUNTY_NY",
    "SAN_DIEGO_COUNTY_CA",
]


def _simulation():
    ids = np.arange(len(COUNTY_FIPS))
    frame = pd.DataFrame(
        {
            f"{entity}_id": ids
            for entity in (
                "person",
                "household",
                "tax_unit",
                "spm_unit",
                "family",
                "marital_unit",
            )
        }
    )
    frame["state_fips"] = [int(fips[:2]) for fips in COUNTY_FIPS]
    frame["county"] = EXPECTED
    return Simulation(dataset=Dataset.from_dataframe(frame, DATASET_YEAR))


def test_local_sales_tax_uses_county_carried_from_dataset_year():
    # The year after the dataset must read the recorded county.
    simulation = _simulation()
    year = DATASET_YEAR + 1
    simulation.set_input(
        "state_sales_tax_income_bracket", year, np.full(len(COUNTY_FIPS), 8)
    )
    simulation.set_input("tax_unit_size", year, np.ones(len(COUNTY_FIPS)))

    assert ("county", simulation.branch_name, as_period(DATASET_YEAR)) in (
        simulation._user_input_keys
    )
    assert simulation.calculate("county", year).decode_to_str()[1] == "KINGS_COUNTY_NY"
    assert not any(
        name == "county" and input_period == as_period(year)
        for name, _, input_period in simulation._user_input_keys
    )

    # Kings County uses NYC's 8.875% combined rate and IRS Local Table A.
    assert simulation.calculate("local_sales_tax", year)[1] == pytest.approx(585)
    assert simulation.calculate("combined_sales_tax_rate", year)[1] == pytest.approx(
        0.08875
    )
    assert simulation.calculate("local_sales_tax_table", year).decode_to_str()[1] == "A"


def test_calculated_county_shadowing_same_year_input_is_not_supplied():
    simulation = _simulation()
    year = DATASET_YEAR + 1
    simulation.set_input("county", year, County.encode(np.array(MOVED_COUNTIES)))
    branch = simulation.get_branch("shadowed")
    # Match the earlier input so only the hidden same-year input rules it out.
    branch.get_holder("county").put_in_cache(
        County.encode(np.array(EXPECTED)), as_period(year), branch.branch_name
    )

    assert (
        _supplied_input(branch.populations["household"], as_period(year), "county")
        is None
    )


def test_calculated_county_shadowing_source_input_is_not_supplied():
    simulation = _simulation()
    branch = simulation.get_branch("shadowed")
    # Equal values still cannot give this calculated cache input provenance.
    branch.get_holder("county").put_in_cache(
        County.encode(np.array(EXPECTED)), as_period(DATASET_YEAR), branch.branch_name
    )

    assert (
        _supplied_input(
            branch.populations["household"], as_period(DATASET_YEAR + 1), "county"
        )
        is None
    )


def test_carried_county_uses_the_input_in_force():
    simulation = _simulation()
    branch = simulation.get_branch("moved")
    branch.set_input(
        "county", DATASET_YEAR + 2, County.encode(np.array(MOVED_COUNTIES))
    )
    # The 2024 observation is in force in 2025. The 2026 input starts later.
    supplied = _supplied_input(branch.household, as_period(DATASET_YEAR + 1), "county")
    assert supplied.decode_to_str().tolist() == EXPECTED
