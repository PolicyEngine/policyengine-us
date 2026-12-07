"""Microsimulation & chunked-calculation compatibility for Medicaid ESI secondary-payer pricing.

Why in ``tests/microsimulation``: exercises ``USSingleYearDataset``,
``Microsimulation``, stored ``medicaid_slcsp_relative_cost_index`` weight-linearity
(#8669), and cross-chunk ``calculate_chunked`` exactness across mixed ``has_esi``
cohorts.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_us import Microsimulation
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.tools.calculate_chunked import calculate_chunked


def test_stored_relative_index_preserves_weight_linearity_and_cross_chunk_exactness_with_esi():
    """Storing medicaid_slcsp_relative_cost_index keeps medicaid_cost strictly
    linear in household weights (#8669) and exact under calculate_chunked even
    when two adults in the same (state, cell) land in different chunks."""
    year = 2026
    base_dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3, 4],
                "person_household_id": [1, 2, 3, 4],
                "person_tax_unit_id": [1, 2, 3, 4],
                "person_family_id": [1, 2, 3, 4],
                "person_spm_unit_id": [1, 2, 3, 4],
                "person_marital_unit_id": [1, 2, 3, 4],
                # Persons 1 & 2 share the (NJ, ADULT_OTHER) cell with raw indices
                # 100 and 300 (relative indices 0.5 and 1.5); person 3 is CHILD;
                # person 4 is MEDICARE_DUAL_NON_LTSS.
                "age": [30, 50, 10, 70],
                "is_medicaid_eligible": [True, True, True, True],
                "takes_up_medicaid_if_eligible": [True, True, True, True],
                "has_esi": [False, True, True, True],
                "medicaid_slcsp_cost_index": [100.0, 300.0, 150.0, 400.0],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3, 4],
                "household_weight": [100.0, 100.0, 100.0, 100.0],
                "state_fips": [34, 34, 34, 34],  # NJ
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2, 3, 4]}),
        family=pd.DataFrame({"family_id": [1, 2, 3, 4]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2, 3, 4]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2, 3, 4]}),
        time_period=year,
    )
    full_sim = Microsimulation(dataset=base_dataset)
    stored_rel = np.asarray(
        full_sim.calculate(
            "medicaid_slcsp_relative_cost_index", year, use_weights=False
        )
    )
    np.testing.assert_allclose(stored_rel, [0.5, 1.5, 1.0, 1.0], rtol=1e-6)
    expected_full_cost = np.asarray(
        full_sim.calculate("medicaid_cost", year, use_weights=False)
    )
    expected_full_sum = float(full_sim.calculate("medicaid_cost", year).sum())

    # Attach precomputed medicaid_slcsp_relative_cost_index as a stored input.
    person_with_rel = base_dataset.person.copy()
    person_with_rel["medicaid_slcsp_relative_cost_index"] = stored_rel
    stored_dataset = USSingleYearDataset(
        person=person_with_rel,
        household=base_dataset.household.copy(),
        tax_unit=base_dataset.tax_unit.copy(),
        family=base_dataset.family.copy(),
        spm_unit=base_dataset.spm_unit.copy(),
        marital_unit=base_dataset.marital_unit.copy(),
        time_period=year,
    )

    # 1. Exact agreement under calculate_chunked with household_chunks=[0, 1, 0, 1]
    # so the two ADULT_OTHER enrollees (hh 1 & hh 2) land in different chunks,
    # directly catching any chunk-local normalization regression.
    chunked = calculate_chunked(
        lambda chunk: Microsimulation(dataset=chunk),
        ["medicaid_cost"],
        year,
        2,
        dataset=stored_dataset,
        household_chunks=[0, 1, 0, 1],
    )
    np.testing.assert_allclose(
        chunked.entities["person"]["medicaid_cost"].to_numpy(),
        expected_full_cost,
        rtol=1e-12,
    )
    assert chunked.weighted_sums["medicaid_cost"] == pytest.approx(
        expected_full_sum, rel=1e-12
    )

    # 2. Strict linearity in Populace household weights (reweighting leaves
    # per-person medicaid_cost unchanged and scales weighted total linearly).
    reweighted_hh = base_dataset.household.copy()
    new_weights = np.array([250.0, 50.0, 400.0, 75.0])
    reweighted_hh["household_weight"] = new_weights
    reweighted_dataset = USSingleYearDataset(
        person=person_with_rel.copy(),
        household=reweighted_hh,
        tax_unit=base_dataset.tax_unit.copy(),
        family=base_dataset.family.copy(),
        spm_unit=base_dataset.spm_unit.copy(),
        marital_unit=base_dataset.marital_unit.copy(),
        time_period=year,
    )
    reweighted_sim = Microsimulation(dataset=reweighted_dataset)
    reweighted_cost = np.asarray(
        reweighted_sim.calculate("medicaid_cost", year, use_weights=False)
    )
    np.testing.assert_allclose(reweighted_cost, expected_full_cost, rtol=1e-12)
    assert float(
        reweighted_sim.calculate("medicaid_cost", year).sum()
    ) == pytest.approx(float(np.dot(new_weights, expected_full_cost)), rel=1e-12)
