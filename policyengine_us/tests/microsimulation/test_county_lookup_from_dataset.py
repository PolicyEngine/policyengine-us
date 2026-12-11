import pandas as pd
import pytest

from policyengine_us import Microsimulation
from policyengine_us.data.dataset_schema import USSingleYearDataset


def test_minnesota_ccap_recovers_fips_with_stored_unknown_county():
    household_ids = [1, 1, 2]
    dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1, 2, 3],
                "person_household_id": household_ids,
                "person_tax_unit_id": household_ids,
                "person_spm_unit_id": household_ids,
                "person_family_id": household_ids,
                "person_marital_unit_id": household_ids,
                "age": [0, 0, 0],
                "childcare_hours_per_day": [9, 9, 9],
                "childcare_hours_per_week": [45, 45, 45],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2],
                "state_fips": [27, 27],
                "county_str": ["NOT_A_COUNTY_MN", "NOT_A_COUNTY_MN"],
                "county": ["UNKNOWN", "HENNEPIN_COUNTY_MN"],
                "county_fips": ["27005", "27005"],
                "household_weight": [1.0, 1.0],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1, 2]}),
        family=pd.DataFrame({"family_id": [1, 2]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1, 2]}),
        time_period=2026,
    )
    simulation = Microsimulation(dataset=dataset, dataset_end_year=2026)
    month = "2026-01"
    simulation.set_input("mn_ccap_eligible_child", month, [True] * 3)
    simulation.set_input("mn_ccap_provider_type", month, ["FAMILY_CHILD_CARE"] * 3)

    rate = simulation.calculate("mn_ccap_provider_rate", month)

    # Becker and Hennepin pay $205 and $250 a week for infant family care.
    assert rate.tolist() == pytest.approx([888.33, 888.33, 1083.33], abs=0.01)
