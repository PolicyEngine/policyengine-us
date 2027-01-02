"""Nebraska's personal exemption credits are the same however a file is split."""

import numpy as np
import pandas as pd
import pytest

from policyengine_us.data.dataset_schema import (
    US_ENTITIES,
    USMultiYearDataset,
    USSingleYearDataset,
)
from policyengine_us.tools.calculate_chunked import calculate_chunked

YEAR = 2026


def _two_homes(entity, name, values):
    """A parent of 35 with a child of 8 and one of 39 with a child of 5.

    Neither parent has wages, each person is a marital unit, and the file
    stores one calculated variable.
    """
    homes = [1, 1, 2, 2]
    person = pd.DataFrame({"person_id": [1, 2, 3, 4], "age": [35, 8, 39, 5]})
    tables = {"person": person}
    for group in US_ENTITIES:
        if group != "person":
            ids = person.person_id if group == "marital_unit" else homes
            person[f"person_{group}_id"] = ids
            tables[group] = pd.DataFrame({f"{group}_id": np.unique(ids)})
    tables["household"]["household_weight"] = 1.0
    tables["household"]["state_fips"] = 31
    tables[entity][name] = values
    return USMultiYearDataset(
        datasets=[USSingleYearDataset(**tables, time_period=YEAR)]
    )


@pytest.mark.parametrize(
    "entity, name, values, expected",
    [
        # The file stores a credit of zero for every return, so only the filer
        # counts: without tax or earnings the return takes no federal credit.
        ("tax_unit", "ctc", 0.0, 176),
        ("tax_unit", "ctc_value", 0.0, 176),
        ("tax_unit", "refundable_ctc", 0.0, 176),
        # Stored roles hide nothing about a parent and a child. One filer.
        ("person", "is_tax_unit_head", [True, False, True, False], 176),
        ("person", "is_tax_unit_spouse", False, 176),
        ("person", "is_tax_unit_head_or_spouse", [True, False, True, False], 176),
    ],
)
def test_ne_exemptions_are_equal_in_one_file_and_in_two_chunks(
    entity, name, values, expected
):
    from policyengine_us import Microsimulation

    def exemptions(household_chunks):
        result = calculate_chunked(
            lambda chunk: Microsimulation(dataset=chunk),
            ["ne_exemptions"],
            YEAR,
            2,
            dataset=_two_homes(entity, name, values),
            household_chunks=household_chunks,
        )
        return result.entities["tax_unit"].ne_exemptions.tolist()

    whole_file = exemptions([0, 0])
    assert whole_file == [expected, expected]
    assert exemptions([0, 1]) == whole_file


def test_ne_exemptions_beside_each_calculated_ctc_input():
    """A neighbor's entry must not erase a federal credit the home takes."""
    from policyengine_us import Simulation

    year = 2025

    def simulation(homes, entry=None):
        people, returns, households = {}, {}, {}
        for index, (ages, wages, _) in enumerate(homes):
            home = f"home_{index}"
            members = [f"{home}_{i}" for i in range(len(ages))]
            for member, age in zip(members, ages):
                people[member] = {"age": {year: age}}
            people[members[0]]["employment_income"] = {year: wages}
            returns[home] = {"members": members}
            households[home] = {"members": members, "state_code": {year: "NE"}}
        if entry is not None:
            people["neighbor"] = {
                "age": {year: 36},
                "employment_income": {year: 20_000},
            }
            returns["other"] = {"members": ["neighbor"]}
            households["other"] = {"members": ["neighbor"], "state_code": {year: "NE"}}
            target = (
                people["neighbor"] if entry.entity.key == "person" else returns["other"]
            )
            target[entry.name] = {year: True if entry.value_type is bool else 1}
        return Simulation(
            situation={"people": people, "tax_units": returns, "households": households}
        )

    # Nebraska line 18 gives $171 per filer and per federal credit taken.
    homes = [
        ((44, 43, 70), 60_000, 513),
        ((35, 8), 22_000, 342),
    ]
    # These limit the credit taken after the calculation of ctc itself.
    names = {
        "income_tax_main_rates",
        "regular_tax_before_credits",
        "ctc_tax_liability_after_preceding_credits",
    }
    for home in homes:
        alone = simulation([home])
        alone.trace = True
        alone.calculate("ctc", year)
        # Keep nonzero amounts and true flags. Parent row positions are
        # internal to a simulation and cannot be supplied as inputs.
        active = set()
        for node in alone.tracer.browse_trace():
            if str(node.period) != str(year):
                continue
            name = node.name
            variable = alone.tax_benefit_system.get_variable(name)
            if variable.entity.key not in ("person", "tax_unit"):
                continue
            if not variable.get_formula(year) or hasattr(variable, "possible_values"):
                continue
            if name in ("co_resident_parent_1_index", "co_resident_parent_2_index"):
                continue
            if node.value is not None and np.any(node.value != 0):
                active.add(name)
        assert "ctc" in active
        names.update(active)
        assert alone.calculate("ne_exemptions", year)[0] == home[2]

    # Both homes have only age and wages entered. Keep each calculated
    # entry in a separate simulation so no other entry can mask a failure.
    expected = [amount for _, _, amount in homes]
    for name in sorted(names):
        paired = simulation(homes, alone.tax_benefit_system.get_variable(name))
        assert paired.calculate("ne_exemptions", year)[:2].tolist() == expected, name
