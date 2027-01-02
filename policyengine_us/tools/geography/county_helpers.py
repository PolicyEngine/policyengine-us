from functools import lru_cache
from importlib import resources
from pathlib import Path

import numpy as np
import pandas as pd

from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


DATA_FOLDER = Path("data")
COUNTY_FIPS_DATASET_FILENAME = "county_fips_2020.csv.gz"
COUNTY_FIPS_PACKAGE = "policyengine_us.data"


def county_has_state_suffix(county: np.ndarray, state_code: str) -> np.ndarray:
    """Match county suffixes without ASCII-decoding UTF-8 byte inputs.

    Core can store bytes inside object arrays, so match each value with a
    suffix of the same type and leave the county lookup keys unchanged.
    """
    suffix = f"_{state_code}"
    byte_suffix = suffix.encode("utf-8")
    return np.fromiter(
        (
            value.endswith(byte_suffix)
            if isinstance(value, bytes)
            else str(value).endswith(suffix)
            for value in county
        ),
        dtype=bool,
        count=len(county),
    )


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


@lru_cache(maxsize=None)
def county_str_by_fips() -> "pd.Series[str]":
    """Name of each county in the County enum, by five-digit county FIPS code.

    A county that the enum doesn't have maps to UNKNOWN."""
    counties = load_county_fips_dataset().drop_duplicates("county_fips")
    positions = map_county_string_to_enum(counties["county_name"], counties["state"])
    return pd.Series(
        np.array(County._member_names_)[positions.to_numpy()],
        index=counties["county_fips"].to_numpy(),
    )


def readable_text(values):
    """Entered text as str. Core can store it as UTF-8 bytes.

    Bytes that aren't UTF-8 match no county name or code.
    """
    return np.array(
        [
            value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
            for value in np.asarray(values)
        ],
        dtype=str,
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
