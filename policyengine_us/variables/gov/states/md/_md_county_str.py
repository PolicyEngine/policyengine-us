from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)


def md_county_str(household, period):
    """county_str, with Allegany County for a Maryland household that has none.

    A Maryland household with no county that runs alone takes the state's first
    county, Allegany. In a batch where another household supplies a county, Core
    skips that formula and gives it a blank or UNKNOWN. Give it the same county
    here, so that its results don't depend on who else is in the batch.
    """
    county = household_county_str(household, period.this_year)
    in_md = household("state_code_str", period.this_year) == "MD"
    missing = (county == "") | (county == "UNKNOWN")
    return where(in_md & missing, "ALLEGANY_COUNTY_MD", county)
