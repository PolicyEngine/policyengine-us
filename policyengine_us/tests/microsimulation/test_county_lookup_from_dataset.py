import pandas as pd
import pytest

from policyengine_us import Microsimulation
from policyengine_us.data.dataset_schema import USSingleYearDataset


def test_minnesota_ccap_recovers_fips_with_stored_unknown_county():
    dataset = USSingleYearDataset(
        person=pd.DataFrame(
            {
                "person_id": [1],
                "person_household_id": [1],
                "person_tax_unit_id": [1],
                "person_spm_unit_id": [1],
                "person_family_id": [1],
                "person_marital_unit_id": [1],
                "age": [0],
                "childcare_hours_per_week": [45],
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1],
                "state_fips": [27],
                "county": ["UNKNOWN"],
                "county_fips": ["27005"],
                "household_weight": [1.0],
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}),
        family=pd.DataFrame({"family_id": [1]}),
        marital_unit=pd.DataFrame({"marital_unit_id": [1]}),
        time_period=2026,
    )
    simulation = Microsimulation(dataset=dataset, dataset_end_year=2026)
    month = "2026-01"
    simulation.set_input("mn_ccap_eligible_child", month, [True])
    simulation.set_input("mn_ccap_provider_type", month, ["FAMILY_CHILD_CARE"])

    rate = simulation.calculate("mn_ccap_provider_rate", month)

    # Becker's family infant weekly rate is $205, or $888.33 per month.
    assert rate.values[0] == pytest.approx(888.33, abs=0.01)
