from policyengine_us.model_api import *


class in_nyc(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    label = "Is in NYC"

    def formula(household, period, parameters):
        state = household("state_code", period)
        place = np.asarray(household("place_fips", period)).astype(str)
        # Canonical Census place condition for New York City (state 36, place 51000).
        in_nyc_place = (state == StateCode.NY) & (place == "51000")
        # Legacy datasets that store county_fips without block_geoid/place_fips
        # still identify NYC by its five coterminous borough counties.
        block = np.asarray(household("block_geoid", period)).astype(str)
        no_block_or_place = (block == "") & (place == "")
        if not no_block_or_place.any():
            return in_nyc_place
        county_fips = np.asarray(household("county_fips", period)).astype(str)
        in_nyc_county = np.isin(
            county_fips,
            ["36005", "36047", "36061", "36081", "36085"],
        )
        return where(no_block_or_place, in_nyc_county, in_nyc_place)
