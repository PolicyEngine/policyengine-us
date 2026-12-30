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
        # A stored credit of zero looks like one that Core filled in, so both
        # people count, 2 × $176. By law $176: without tax or earnings the
        # return takes no federal credit.
        ("tax_unit", "ctc", 0.0, 352),
        ("tax_unit", "ctc_value", 0.0, 352),
        ("tax_unit", "refundable_ctc", 0.0, 352),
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
