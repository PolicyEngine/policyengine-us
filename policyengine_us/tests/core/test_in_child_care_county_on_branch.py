"""A county added after the Indiana child care ceiling was calculated."""

import numpy as np
import pytest

from policyengine_us import Simulation

# Age four, licensed center, a month: weekly ceiling * 52 / 12.
CASES = {
    # Marion County's sheet without a county (231), then Adams County's (219).
    2025: (1_001, 949, "ADAMS_COUNTY_IN", "18001"),
    # The mixed county group without a county (191), then the urban one (203).
    2026: (827.67, 879.67, "MARION_COUNTY_IN", "18097"),
}


@pytest.mark.parametrize("variable", ["county", "county_str", "county_fips"])
@pytest.mark.parametrize("year", CASES)
def test_a_county_added_on_a_branch_replaces_the_ceiling(year, variable):
    before, after, name, fips = CASES[year]
    month = f"{year}-01"
    child = {
        "age": {year: 4},
        "in_ccdf_provider_type": {month: "LICENSED_CENTER"},
        "in_ccdf_eligible_child": {month: True},
    }
    household = {"members": ["child"], "state_code": {year: "IN"}}
    simulation = Simulation(
        situation={"people": {"child": child}, "households": {"household": household}}
    )
    ceiling = simulation.calculate("in_ccdf_max_rate_per_child", month)
    assert ceiling[0] == pytest.approx(before, abs=0.01)
    branch = simulation.get_branch("with_county")
    value = fips if variable == "county_fips" else name
    branch.set_input(variable, year, np.array([value], dtype=object))
    ceiling = branch.calculate("in_ccdf_max_rate_per_child", month)
    assert ceiling[0] == pytest.approx(after, abs=0.01)


@pytest.mark.parametrize(
    "regions, ceilings",
    [
        # Infants in a licensed center, weekly: urban 411, mixed 387, rural 369.
        (None, (1_677, 1_781)),
        (["MIXED", "RURAL"], (1_677, 1_599)),
        (["URBAN", "MIXED"], (1_781, 1_677)),
    ],
)
def test_county_groups_set_on_a_branch_hold_for_every_child(regions, ceilings):
    month = "2026-01"
    infant = {
        "age": {2026: 0},
        "in_ccdf_provider_type": {month: "LICENSED_CENTER"},
        "in_ccdf_eligible_child": {month: True},
    }
    people = {"entered": {**infant, "in_ccdf_rate_region": {month: "MIXED"}}}
    people["left_out"] = infant
    home = {
        "members": list(people),
        "state_code": {2026: "IN"},
        "county": {2026: "MARION_COUNTY_IN"},
    }
    simulation = Simulation(
        situation={"people": people, "households": {"household": home}}
    )
    branch = simulation.get_branch("with_regions")
    if regions:
        values = np.array(regions, dtype=object)
        branch.set_input("in_ccdf_rate_region", month, values)
    result = branch.calculate("in_ccdf_max_rate_per_child", month)
    assert result.tolist() == pytest.approx(ceilings, abs=0.01)
