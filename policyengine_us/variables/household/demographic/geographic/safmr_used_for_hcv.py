from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.fmr import small_area_fair_market_rents

# Metro labels in the HUD ZIP rent file. In the three metros added for
# Georgia, a ZIP can cross into a county outside the designated HUD area.
DESIGNATED_METROS = {
    "Beaumont-Port Arthur, TX",
    "Dallas, TX",
    "Fort Worth, TX",
    "Kansas City, KS",
    "San Antonio, TX",
    "Wichita, KS",
}
GEORGIA_METRO_COUNTIES = {
    "Atlanta, GA": (
        "13013",
        "13015",
        "13045",
        "13057",
        "13063",
        "13067",
        "13077",
        "13085",
        "13089",
        "13097",
        "13113",
        "13117",
        "13121",
        "13135",
        "13149",
        "13151",
        "13159",
        "13217",
        "13223",
        "13227",
        "13231",
        "13247",
        "13255",
        "13297",
    ),
    "Augusta, GA-SC": ("13033", "13073", "13189", "13245", "45003", "45037"),
    "Chattanooga, TN-GA": ("13047", "13083", "13295", "47065", "47115", "47153"),
}
# The rent file starts later than HUD's Atlanta designation (April 2018).
# Before its first year for these metros, the county rent applies.
FIRST_GEORGIA_METRO_YEAR = small_area_fair_market_rents.loc[
    small_area_fair_market_rents["hud_area_name"].isin(list(GEORGIA_METRO_COUNTIES)),
    "year",
].min()
METRO_BY_ZIP = (
    small_area_fair_market_rents[["zip_code", "hud_area_name"]]
    .drop_duplicates("zip_code")
    .set_index("zip_code")["hud_area_name"]
)


class safmr_used_for_hcv(Variable):
    value_type = bool
    entity = Household
    label = "Small area fair market rent used for purposes of the Housing Choice Voucher Program"
    documentation = (
        "Whether the household's ZIP code falls in a metropolitan area where HUD "
        "mandates Small Area FMR use as the Housing Choice Voucher payment "
        "standard basis."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/24/888.113",
        "https://www.huduser.gov/portal/datasets/fmr/fmr2025/designated-safmr-areas.pdf#page=1",
        "https://www.huduser.gov/portal/datasets/fmr/fmr2026/FY2026_FMR_Schedule.pdf#page=8",
    )

    def formula(household, period, parameters):
        zip_code = household("zip_code", period)
        zips = pd.Series(np.asarray(zip_code).astype(str)).str.zfill(5)
        metro = zips.map(METRO_BY_ZIP)
        designated = metro.isin(DESIGNATED_METROS)
        if period.start.year >= FIRST_GEORGIA_METRO_YEAR:
            county = pd.Series(household("county_fips", period)).astype(str)
            for area, counties in GEORGIA_METRO_COUNTIES.items():
                designated = designated | (
                    metro.eq(area) & (county.eq("") | county.isin(counties))
                )
        return designated.to_numpy()
