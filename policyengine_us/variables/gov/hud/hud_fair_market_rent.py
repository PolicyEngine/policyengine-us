from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.fmr import (
    available_fmr_years,
    fair_market_rents,
    nearest_fmr_year,
)


EXTRA_BEDROOM_FMR_INCREMENT = 0.15
FMR_LOOKUP = fair_market_rents.astype({"county_fips": str, "bedrooms": int})
# Alaska's Chugach (02063) and Copper River (02066) Census Areas split from
# Valdez-Cordova Census Area (02261) in 2019; HUD adopted the split in FY2023.
HISTORICAL_COUNTY_FIPS_FALLBACK = {
    "02063": "02261",
    "02066": "02261",
}


class hud_fair_market_rent(Variable):
    value_type = float
    entity = Household
    label = "HUD Fair Market Rent"
    unit = USD
    definition_period = YEAR
    reference = "https://www.huduser.gov/portal/datasets/fmr.html"

    def formula(household, period, parameters):
        county_fips = household("county_fips", period)
        bedrooms = household("bedrooms", period)
        lookup_bedrooms = np.clip(bedrooms.astype(int), 0, 4)
        extra_bedrooms = max_(bedrooms - 4, 0)
        year = nearest_fmr_year(period.start.year)
        df = pd.DataFrame(
            {
                "row_id": np.arange(len(county_fips)),
                "county_fips": county_fips,
                "bedrooms": lookup_bedrooms,
                "year": year,
            }
        )
        df["county_fips"] = df["county_fips"].astype(str).str.zfill(5)
        matched = df.merge(
            FMR_LOOKUP,
            on=["county_fips", "bedrooms", "year"],
            how="left",
        )
        monthly_fmr = matched["value"].copy()
        # Same-year Connecticut 2022 planning-region lookup (HUD switched CT
        # from legacy counties 09001-09015 to planning regions 09110-09190 in
        # FY2026) before falling back across years.
        missing = monthly_fmr.isna()
        if missing.any() and df.loc[missing, "county_fips"].str.startswith("09").any():
            from microcosm.geo.countries.us import ct_tract_to_planning_region_map

            tract_to_pr = ct_tract_to_planning_region_map()
            blocks = np.asarray(household("block_geoid", period))
            ct_rows = df.loc[missing, ["row_id", "county_fips", "bedrooms"]].copy()
            ct_pr_fips = []
            for row_id in ct_rows["row_id"].to_numpy():
                raw_bg = blocks[row_id]
                bg_str = (
                    raw_bg.decode("utf-8") if isinstance(raw_bg, bytes) else str(raw_bg)
                ).strip()
                ct_pr_fips.append(
                    tract_to_pr.get(bg_str[:11]) if len(bg_str) >= 11 else None
                )
            ct_rows["county_fips"] = ct_pr_fips
            ct_rows = ct_rows.dropna(subset=["county_fips"]).assign(year=year)
            if not ct_rows.empty:
                ct_matched = ct_rows.merge(
                    FMR_LOOKUP,
                    on=["county_fips", "bedrooms", "year"],
                    how="left",
                ).dropna(subset=["value"])
                monthly_fmr.iloc[ct_matched["row_id"].to_numpy()] = ct_matched[
                    "value"
                ].to_numpy()
        # Same-year historical predecessor county lookup (e.g. Chugach 02063 ->
        # Valdez-Cordova 02261 for FY2022) before falling back across years.
        missing = monthly_fmr.isna()
        if missing.any():
            predecessor = df.loc[missing, ["row_id", "county_fips", "bedrooms"]].copy()
            predecessor["county_fips"] = predecessor["county_fips"].map(
                HISTORICAL_COUNTY_FIPS_FALLBACK
            )
            predecessor = predecessor.dropna(subset=["county_fips"]).assign(year=year)
            if not predecessor.empty:
                pred_matched = predecessor.merge(
                    FMR_LOOKUP,
                    on=["county_fips", "bedrooms", "year"],
                    how="left",
                ).dropna(subset=["value"])
                monthly_fmr.iloc[pred_matched["row_id"].to_numpy()] = pred_matched[
                    "value"
                ].to_numpy()
        fallback_years = sorted(
            [candidate for candidate in available_fmr_years if candidate < year],
            reverse=True,
        ) + sorted([candidate for candidate in available_fmr_years if candidate > year])
        for fallback_year in fallback_years:
            missing = monthly_fmr.isna()
            if not missing.any():
                break
            fallback = df.loc[missing, ["row_id", "county_fips", "bedrooms"]].assign(
                year=fallback_year
            )
            fallback_matched = fallback.merge(
                FMR_LOOKUP,
                on=["county_fips", "bedrooms", "year"],
                how="left",
            ).dropna(subset=["value"])
            monthly_fmr.iloc[fallback_matched["row_id"].to_numpy()] = fallback_matched[
                "value"
            ].to_numpy()
        monthly_fmr = monthly_fmr.fillna(0).to_numpy()
        bedroom_adjustment = 1 + EXTRA_BEDROOM_FMR_INCREMENT * extra_bedrooms
        return monthly_fmr * bedroom_adjustment * MONTHS_IN_YEAR
