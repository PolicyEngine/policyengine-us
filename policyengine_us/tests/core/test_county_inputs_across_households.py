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


def _area_and_price(households, year):
    """Rating area and January age-zero benchmark of each household."""
    units = {name: {"members": [name]} for name in households}
    simulation = Simulation(
        situation={
            "people": {name: {"age": {year: 40}} for name in households},
            "tax_units": units,
            "spm_units": units,
            "families": units,
            "marital_units": units,
            "households": {
                name: {
                    "members": [name],
                    **{key: {year: value} for key, value in household.items()},
                }
                for name, household in households.items()
            },
        }
    )
    area = simulation.calculate("slcsp_rating_area", year).tolist()
    price = simulation.calculate("slcsp_age_0", f"{year}-01").tolist()
    return dict(zip(households, zip(area, price)))


@pytest.mark.parametrize("year, harris", [(2026, 354.22004), (2027, 400.33521)])
def test_a_neighbor_that_names_its_county_by_string(year, harris):
    """Core gives the other households a blank county_str."""
    string = {"state_code": "TX", "county_str": "DALLAS_COUNTY_TX"}
    together = _area_and_price({**HOUSEHOLDS, "string": string}, year)
    for name, household in HOUSEHOLDS.items():
        alone = _area_and_price({name: household}, year)[name]
        assert together[name] == pytest.approx(alone), name
    assert together["name"] == pytest.approx((10, harris))
    assert together["string"][0] == 8


def test_a_code_from_another_state_is_not_used():
    """Both households fall back to their state's area price and county tax."""
    units = {name: {"members": [name]} for name in ("moved", "stale", "neighbor")}
    simulation = Simulation(
        situation={
            "people": {name: {"age": {YEAR: 40}} for name in units},
            "tax_units": {
                name: {**unit, "md_taxable_income": {YEAR: 50_000}}
                for name, unit in units.items()
            },
            "spm_units": units,
            "families": units,
            "marital_units": units,
            "households": {
                "moved": {
                    "members": ["moved"],
                    "state_code": {YEAR - 1: "TX", YEAR: "MD"},
                    "county_fips": {YEAR - 1: "48201"},
                },
                "stale": {
                    "members": ["stale"],
                    "state_code": {YEAR - 1: "DE", YEAR: "DE"},
                    "county_fips": {YEAR: "48201"},
                },
                "neighbor": {
                    "members": ["neighbor"],
                    "state_code": {YEAR - 1: "MD", YEAR: "MD"},
                    "county": {YEAR: "CARROLL_COUNTY_MD"},
                },
            },
        }
    )
    assert simulation.calculate("county_str", YEAR).tolist() == [
        "UNKNOWN",
        "UNKNOWN",
        "CARROLL_COUNTY_MD",
    ]
    # Maryland's and Delaware's area 1 prices.
    price = simulation.calculate("slcsp_age_0", f"{YEAR}-01").tolist()
    assert price[:2] == pytest.approx([248, 414])
    # With no county, the model uses Allegany County's 3.2%. Carroll's is 3.03%.
    tax = simulation.calculate("md_flat_rate_county_tax", YEAR).tolist()
    assert tax == pytest.approx([1_600, 0, 1_515])


def test_a_string_neighbor_does_not_fill_a_county_from_another_state():
    """Core carries the mover's Texas code into its Maryland year.

    When a neighbor names its county by string, Core leaves the mover's
    county_str blank, and that code must not fill it.
    """
    units = {name: {"members": [name]} for name in ("moved", "neighbor")}
    simulation = Simulation(
        situation={
            "people": {name: {"age": {YEAR: 40}} for name in units},
            "tax_units": units,
            "spm_units": units,
            "families": units,
            "marital_units": units,
            "households": {
                "moved": {
                    "members": ["moved"],
                    "state_code": {YEAR - 1: "TX", YEAR: "MD"},
                    "county_fips": {YEAR - 1: "48201"},
                },
                "neighbor": {
                    "members": ["neighbor"],
                    "state_code": {YEAR - 1: "MD", YEAR: "MD"},
                    "county_str": {YEAR: "CARROLL_COUNTY_MD"},
                },
            },
        }
    )
    # Maryland's area 1 price, as with a neighbor that gives its county by code.
    assert simulation.calculate("slcsp_rating_area", YEAR).tolist()[0] == 1
    price = simulation.calculate("slcsp_age_0", f"{YEAR}-01").tolist()
    assert price[0] == pytest.approx(248)


@pytest.mark.parametrize("neighbor", [False, True])
@pytest.mark.parametrize(
    "variable, value, dallas",
    [
        ("county", "HARRIS_COUNTY_TX", "DALLAS_COUNTY_TX"),
        ("county_str", "HARRIS_COUNTY_TX", "DALLAS_COUNTY_TX"),
        ("county_fips", "48201", "48113"),
    ],
)
def test_a_county_added_on_a_branch_replaces_a_calculated_price(
    variable, value, dallas, neighbor
):
    people = {"person": {"age": {YEAR: 40}}}
    households = {
        "household": {
            "members": ["person"],
            "state_code": {YEAR: "TX"},
            "slcsp_rating_area": {YEAR: 10},
        }
    }
    values = [value]
    if neighbor:
        # Core then gives the first household a blank county_str.
        people["neighbor"] = {"age": {YEAR: 40}}
        households["neighbor"] = {
            "members": ["neighbor"],
            "state_code": {YEAR: "TX"},
            "county_str": {YEAR: "DALLAS_COUNTY_TX"},
        }
        values.append(dallas)
    simulation = Simulation(situation={"people": people, "households": households})
    january, february = f"{YEAR}-01", f"{YEAR}-02"
    area_price = simulation.calculate("slcsp_age_0", january)[0]
    branch = simulation.get_branch("with_county")
    branch.set_input(variable, YEAR, values)
    assert branch.calculate("slcsp_age_0", january)[0] == pytest.approx(354.22004)
    assert branch.calculate("slcsp_age_0", february)[0] == pytest.approx(354.22004)
    assert simulation.calculate("slcsp_age_0", january)[0] == area_price == 408
