from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

FOLDER = Path(__file__).parent

income_limits = pd.read_csv(
    FOLDER / "section8_income_limits.csv",
    dtype={"county_fips": str},
)
available_income_limit_years = sorted(income_limits["year"].unique().tolist())


# Alaska's Chugach (02063) and Copper River (02066) Census Areas split from
# Valdez-Cordova Census Area (02261) in 2019; HUD adopted the split in FY2023.
HISTORICAL_COUNTY_FIPS_FALLBACK = {
    "02063": "02261",
    "02066": "02261",
}


@lru_cache
def _income_limits_for_exact_year(year: int) -> pd.DataFrame:
    return (
        income_limits[income_limits["year"] == year]
        .drop_duplicates("county_fips", keep="last")
        .reset_index(drop=True)
    )


@lru_cache
def _income_limits_for_year(year: int) -> pd.DataFrame:
    prior = (
        income_limits[income_limits["year"] <= year]
        .sort_values(["county_fips", "year"])
        .drop_duplicates("county_fips", keep="last")
    )
    later = (
        income_limits[income_limits["year"] > year]
        .sort_values(["county_fips", "year"])
        .drop_duplicates("county_fips", keep="first")
    )
    if len(prior) == 0:
        return later.reset_index(drop=True)
    if len(later) == 0:
        return prior.reset_index(drop=True)
    missing_later = later[~later["county_fips"].isin(prior["county_fips"])]
    return pd.concat([prior, missing_later], ignore_index=True)


def _county_fips_series(county_fips: np.ndarray) -> pd.Series:
    return (
        pd.Series(np.asarray(county_fips).astype(str))
        .str.strip()
        .str.replace(r"^(\d+)\.0+$", r"\1", regex=True)
        .str.zfill(5)
    )


def _resolve_income_limit_rows(
    county_fips: np.ndarray,
    year: int,
    columns: list[str],
    *,
    block_geoid: np.ndarray | None = None,
) -> pd.DataFrame:
    cf_series = _county_fips_series(county_fips)
    df = pd.DataFrame({"row_id": np.arange(len(cf_series)), "county_fips": cf_series})

    exact_table = _income_limits_for_exact_year(year)[["county_fips", *columns]]
    matched = df.merge(exact_table, on="county_fips", how="left")
    result = matched[columns].copy()

    # Same-year Connecticut 2022 planning-region lookup (HUD adopted CT
    # planning regions 09110-09190 in FY2025 for Section 8 income limits)
    # before falling back to prior/later years.
    missing = result[columns[0]].isna()
    if (
        missing.any()
        and block_geoid is not None
        and df.loc[missing, "county_fips"].str.startswith("09").any()
    ):
        from microcosm.geo.countries.us import ct_tract_to_planning_region_map

        tract_to_pr = ct_tract_to_planning_region_map()
        blocks = np.asarray(block_geoid)
        ct_rows = df.loc[missing, ["row_id"]].copy()
        ct_pr = []
        for row_id in ct_rows["row_id"].to_numpy():
            raw_bg = blocks[row_id]
            bg_str = (
                raw_bg.decode("utf-8") if isinstance(raw_bg, bytes) else str(raw_bg)
            ).strip()
            ct_pr.append(tract_to_pr.get(bg_str[:11]) if len(bg_str) >= 11 else None)
        ct_rows["county_fips"] = ct_pr
        ct_rows = ct_rows.dropna(subset=["county_fips"])
        if not ct_rows.empty:
            ct_matched = ct_rows.merge(
                exact_table, on="county_fips", how="left"
            ).dropna(subset=[columns[0]])
            if not ct_matched.empty:
                result.iloc[ct_matched["row_id"].to_numpy()] = ct_matched[
                    columns
                ].to_numpy()

    # Same-year historical predecessor county lookup (e.g. Chugach 02063 ->
    # Valdez-Cordova 02261 for FY2022) before falling back across years.
    missing = result[columns[0]].isna()
    if missing.any():
        pred_rows = df.loc[missing, ["row_id", "county_fips"]].copy()
        pred_rows["county_fips"] = pred_rows["county_fips"].map(
            HISTORICAL_COUNTY_FIPS_FALLBACK
        )
        pred_rows = pred_rows.dropna(subset=["county_fips"])
        if not pred_rows.empty:
            pred_matched = pred_rows.merge(
                exact_table, on="county_fips", how="left"
            ).dropna(subset=[columns[0]])
            if not pred_matched.empty:
                result.iloc[pred_matched["row_id"].to_numpy()] = pred_matched[
                    columns
                ].to_numpy()

    # Fallback across years (preferring latest year <= requested, then earliest > requested),
    # checking CT planning region (for FY2025+ post-transition years) and historical
    # predecessor codes for rows still missing.
    missing = result[columns[0]].isna()
    if missing.any():
        fallback_table = _income_limits_for_year(year)[["county_fips", *columns]]
        if (
            year >= 2025
            and block_geoid is not None
            and df.loc[missing, "county_fips"].str.startswith("09").any()
        ):
            from microcosm.geo.countries.us import ct_tract_to_planning_region_map

            tract_to_pr = ct_tract_to_planning_region_map()
            blocks = np.asarray(block_geoid)
            ct_rows = df.loc[missing, ["row_id"]].copy()
            ct_pr = []
            for row_id in ct_rows["row_id"].to_numpy():
                raw_bg = blocks[row_id]
                bg_str = (
                    raw_bg.decode("utf-8") if isinstance(raw_bg, bytes) else str(raw_bg)
                ).strip()
                ct_pr.append(
                    tract_to_pr.get(bg_str[:11]) if len(bg_str) >= 11 else None
                )
            ct_rows["county_fips"] = ct_pr
            ct_rows = ct_rows.dropna(subset=["county_fips"])
            if not ct_rows.empty:
                ct_fb = ct_rows.merge(
                    fallback_table, on="county_fips", how="left"
                ).dropna(subset=[columns[0]])
                if not ct_fb.empty:
                    result.iloc[ct_fb["row_id"].to_numpy()] = ct_fb[columns].to_numpy()

        missing = result[columns[0]].isna()
        if missing.any():
            # Prior-year historical predecessor before forward-year fallback.
            prior_table = (
                income_limits[income_limits["year"] <= year]
                .sort_values(["county_fips", "year"])
                .drop_duplicates("county_fips", keep="last")[["county_fips", *columns]]
            )
            pred_rows = df.loc[missing, ["row_id", "county_fips"]].copy()
            pred_rows["county_fips"] = pred_rows["county_fips"].map(
                HISTORICAL_COUNTY_FIPS_FALLBACK
            )
            pred_rows = pred_rows.dropna(subset=["county_fips"])
            if not pred_rows.empty and not prior_table.empty:
                pred_prior = pred_rows.merge(
                    prior_table, on="county_fips", how="left"
                ).dropna(subset=[columns[0]])
                if not pred_prior.empty:
                    result.iloc[pred_prior["row_id"].to_numpy()] = pred_prior[
                        columns
                    ].to_numpy()

        missing = result[columns[0]].isna()
        if missing.any():
            rem_rows = df.loc[missing, ["row_id", "county_fips"]]
            rem_matched = rem_rows.merge(
                fallback_table, on="county_fips", how="left"
            ).dropna(subset=[columns[0]])
            if not rem_matched.empty:
                result.iloc[rem_matched["row_id"].to_numpy()] = rem_matched[
                    columns
                ].to_numpy()

    return result


def lookup_income_limit(
    county_fips: np.ndarray,
    year: int,
    column: str,
    *,
    block_geoid: np.ndarray | None = None,
) -> np.ndarray:
    matched = _resolve_income_limit_rows(
        county_fips, year, [column], block_geoid=block_geoid
    )
    return matched[column].fillna(0).to_numpy()


def lookup_sized_income_limit(
    county_fips: np.ndarray,
    family_size: np.ndarray,
    year: int,
    prefix: str,
    *,
    block_geoid: np.ndarray | None = None,
) -> np.ndarray:
    columns = [f"{prefix}_{size}" for size in range(1, 9)]
    matched = _resolve_income_limit_rows(
        county_fips, year, columns, block_geoid=block_geoid
    )
    values = matched[columns].fillna(0).to_numpy()
    lookup_size = np.clip(np.asarray(family_size).astype(int), 1, 8)
    return values[np.arange(len(values)), lookup_size - 1]
