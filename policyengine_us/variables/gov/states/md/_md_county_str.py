from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    county_name,
)


def md_county_str(household, period):
    """county_str, filled in for a Maryland household whose name is missing.

    In a batch where another household supplies a county, Core skips the county
    formulas and gives this one a blank or UNKNOWN name. Use the household's
    own county, such as one from its FIPS code, if it is in Maryland.
    Otherwise use Allegany, the state's first county, which is what a Maryland
    household with no county gets when it runs alone. Its results then don't
    depend on who else is in the batch.
    """
    year = period.this_year
    county = household("county_str", year)
    in_md = household("state_code_str", year) == "MD"
    missing = in_md & ((county == "") | (county == "UNKNOWN"))
    if not missing.any():
        return county
    own_county = np.asarray(county_name(household, year)).astype(str)
    own_is_in_md = np.char.endswith(own_county, "_MD")
    filled = where(own_is_in_md, own_county, "ALLEGANY_COUNTY_MD")
    return where(missing, filled, county)
