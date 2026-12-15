from pathlib import Path

import pandas as pd

FOLDER = Path(__file__).parent

medicaid_rating_areas = pd.read_csv(FOLDER / "medicaid_rating_areas.csv")
second_lowest_silver_plan_cost = pd.read_csv(
    FOLDER / "second_lowest_silver_plan_cost.csv"
)
aca_rating_areas = pd.read_csv(FOLDER / "aca_rating_areas.csv")
# Counties whose ACA rating area differs from aca_rating_areas.csv from start_year on,
# from CMS's state geographic rating area pages. Map corrections start in 2026; rows for
# counties whose key aca_rating_areas.csv misspells or lacks (missing_key) start in 2014.
aca_rating_area_corrections = pd.read_csv(
    FOLDER / "aca_rating_area_corrections.csv",
    usecols=["county", "rating_area", "start_year"],
)

# County-wide adult EHB benchmarks. The unique index lets a household
# lookup repeat counties without expanding or sorting the population.
aca_county_slcsp = pd.read_csv(
    FOLDER / "aca_county_slcsp.csv",
    dtype={
        "state": str,
        "county_fips": str,
        "county": str,
        "rating_area": str,
        "plan_id": str,
        "plan_count": "Int64",
        "age40_ehb_cents": "int64",
    },
).set_index(["year", "state", "county", "rating_area"], verify_integrity=True)
