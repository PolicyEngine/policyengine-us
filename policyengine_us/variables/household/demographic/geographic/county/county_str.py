from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_str_by_fips


class county_str(Variable):
    value_type = str
    entity = Household
    label = "County (string)"
    documentation = "County variable, stored as a string"
    definition_period = YEAR

    def formula(household, period, parameters):
        county = household("county", period).decode_to_str()
        if household.simulation.is_over_dataset:
            return county
        # When some households supply a county, Core gives the others UNKNOWN
        # and skips the county formula, which is what reads FIPS codes. Read
        # the code here for a household that has one.
        unknown = county == "UNKNOWN"
        if not unknown.any():
            return county
        fips = household("county_fips", period).astype(str)
        from_fips = county_str_by_fips().reindex(fips).fillna("UNKNOWN")
        return where(unknown, from_fips.to_numpy(dtype=str), county)
