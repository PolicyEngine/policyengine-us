"""A household's county and ACA benchmark must not depend on its neighbors' inputs."""

import pytest

from policyengine_us import Simulation

YEAR = 2026
HOUSEHOLDS = {
    "name": {"state_code": "TX", "county": "HARRIS_COUNTY_TX"},
    "fips": {"state_code": "PA", "county_fips": "42075"},
    "name_and_fips": {
        "state_code": "UT",
        "county": "BEAVER_COUNTY_UT",
        "county_fips": "49001",
    },
    "name_and_state_string": {
        "state_code": "NY",
        "state_code_str": "NY",
        "county": "NASSAU_COUNTY_NY",
    },
    "fips_without_county_price": {"state_code": "CA", "county_fips": "06037"},
}


def _results(*kinds):
    """County, age-zero benchmark and age-40 multiplier of each household."""
    units = {name: {"members": [name]} for name in kinds}
    simulation = Simulation(
        situation={
            "people": {name: {"age": {YEAR: 40}} for name in kinds},
            "tax_units": units,
            "spm_units": units,
            "families": units,
            "marital_units": units,
            "households": {
                name: {
                    "members": [name],
                    **{key: {YEAR: value} for key, value in HOUSEHOLDS[name].items()},
                }
                for name in kinds
            },
        }
    )
    county = simulation.calculate("county_str", YEAR).tolist()
    price = simulation.calculate("slcsp_age_0", f"{YEAR}-01").tolist()
    multiplier = simulation.calculate("slcsp_age_curve_multiplier", f"{YEAR}-01")
    return dict(zip(kinds, zip(county, price, multiplier.tolist())))


def test_neighbors_do_not_change_a_household():
    together = _results(*HOUSEHOLDS)
    for name in HOUSEHOLDS:
        alone = _results(name)[name]
        assert together[name][0] == alone[0], name
        assert together[name][1:] == pytest.approx(alone[1:]), name
    assert together["fips"][0] == "LEBANON_COUNTY_PA"
