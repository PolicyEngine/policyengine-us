from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.income_limits import lookup_income_limit

DENVER_COUNTY_FIPS = "08031"
# The program's parameters start in 2023.
FIRST_MODELED_YEAR = 2023


def denver_median_income(spm_unit, period):
    """The home's median income, or Denver's if a Denver home has none."""
    ami = spm_unit.household("ami", period)
    if period.start.year < FIRST_MODELED_YEAR:
        return ami
    county = np.array([DENVER_COUNTY_FIPS])
    denver = lookup_income_limit(county, period.start.year, "ami")[0]
    in_denver = spm_unit.household("in_denver", period)
    return where(in_denver & (ami == 0), denver, ami)
