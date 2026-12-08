from functools import lru_cache
from importlib import resources
from pathlib import Path

import numpy as np
import pandas as pd

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


DATA_FOLDER = Path("data")
COUNTY_FIPS_DATASET_FILENAME = "county_fips_2020.csv.gz"
COUNTY_FIPS_PACKAGE = "policyengine_us.data"


@lru_cache
def _county_keys_in_state(state_code: str) -> frozenset:
    suffix = f"_{state_code}"
    names = [county.name for county in County if county.name.endswith(suffix)]
    return frozenset(names + [name.encode("utf-8") for name in names])


def county_is_in_state(county: np.ndarray, state_code: str) -> np.ndarray:
    """Recognize county enum keys supplied as text or UTF-8 bytes."""
    keys = _county_keys_in_state(state_code)
    return np.fromiter(
        (value in keys for value in county), dtype=bool, count=len(county)
    )


def county_key_for_lookup(household, period, state_code, fallback):
    """Choose an in-state county key before indexing a parameter table."""
    county = household("county_str", period)
    in_state = household("state_code_str", period) == state_code
    valid_string = county_is_in_state(county, state_code)
    result = np.where(in_state & valid_string, county, fallback).astype(
        object, copy=False
    )
    needs_county = in_state & ~valid_string
    if not needs_county.any():
        return result

    supplied_county = _supplied_county(household, period)
    if supplied_county is not None:
        enum_key = supplied_county.decode_to_str()
        use_enum = needs_county & county_is_in_state(enum_key, state_code)
        result[use_enum] = enum_key[use_enum]
        needs_county &= ~use_enum

    if needs_county.any():
        rows = np.flatnonzero(needs_county)
        fips = household("county_fips", period)[rows].astype(str)
        if (fips != "").any():
            counties = load_county_fips_dataset()
            counties = counties[counties["state"] == state_code].set_index(
                "county_fips"
            )
            counties = counties.reindex(fips)
            valid_fips = counties["county_name"].notna().to_numpy()
            matches = counties.loc[valid_fips]
            mapped = map_county_string_to_enum(matches["county_name"], matches["state"])
            fips_keys = np.asarray(County._member_names_)[mapped.to_numpy()]
            use_fips = county_is_in_state(fips_keys, state_code)
            result[rows[valid_fips][use_fips]] = fips_keys[use_fips]
    return result


def _supplied_county(household, period):
    """Read stored county inputs without calculating a default county."""
    simulation = household.simulation
    if simulation.is_over_dataset:
        holder = simulation.get_holder("county")
        input_periods = holder.get_input_periods(simulation.branch_name)
        if input_periods:
            input_period = period if period in input_periods else max(input_periods)
            return holder.get_array(input_period, simulation.branch_name)
    elif has_input_for_period(simulation, "county", period):
        return household("county", period)


def _read_county_fips_dataset(dataset_file) -> pd.DataFrame:
    return pd.read_csv(
        dataset_file,
        compression="gzip",
        dtype={"county_fips": str},
        encoding="utf-8",
    )


def load_county_fips_dataset() -> pd.DataFrame:
    """
    Load the county FIPS dataset into a pandas DataFrame.
    If the dataset exists in the 'data' folder, load that local copy. Otherwise,
    use the packaged fallback so runtime county lookup does not require network access.
    """

    local_dataset = DATA_FOLDER / COUNTY_FIPS_DATASET_FILENAME
    if local_dataset.is_file():
        return _read_county_fips_dataset(local_dataset)

    package_dataset = resources.files(COUNTY_FIPS_PACKAGE).joinpath(
        COUNTY_FIPS_DATASET_FILENAME
    )
    with package_dataset.open("rb") as dataset_file:
        return _read_county_fips_dataset(dataset_file)


@lru_cache(maxsize=None)
def state_fips_by_state_code() -> "pd.Series[str]":
    """Two-digit state FIPS code of each state code, from the county FIPS
    dataset (a county FIPS code starts with its state's FIPS code)."""
    counties = load_county_fips_dataset()
    return (
        counties.assign(state_fips=counties["county_fips"].str[:2])
        .drop_duplicates("state")
        .set_index("state")["state_fips"]
    )


def map_county_string_to_enum(
    county_name: "pd.Series[str]", state_code: "pd.Series[str]"
) -> "pd.Series[int]":
    """Helper function to map county name and state code to County enum value."""
    county_key = county_name.apply(
        lambda name: (
            name.replace(" ", "_")
            .replace("-", "_")
            .replace(".", "")
            .replace("'", "_")
            .strip()
            .upper()
        )
    )
    county_state = county_key.str.cat(state_code, sep="_")
    county_names = pd.Series(
        np.arange(len(County._member_names_)),
        index=County._member_names_,
    )
    # Names outside the enum (the FIPS dataset also covers territories the
    # enum does not) map to UNKNOWN rather than raising.
    unknown_index = County._member_names_.index("UNKNOWN")
    return (
        county_names.reindex(county_state)
        .fillna(unknown_index)
        .astype(county_names.dtype)
    )
