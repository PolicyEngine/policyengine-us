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
        from_fips = from_fips.to_numpy(dtype=str)
        # Core carries a code to later years, so a household that has moved can
        # still have one from its old state.
        state = household("state_code", period).decode_to_str().astype(str)
        in_state = np.char.endswith(from_fips, np.char.add("_", state))
        return where(unknown & in_state, from_fips, county)
