from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_provider_type import (
    COCCAPProviderType,
)
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)


def rate_county(person, period):
    year = period.this_year
    county = household_county_str(person.household, year)
    # Core can supply UTF-8 bytes alongside strings in an object array.
    county = np.array(
        [c.decode("utf-8") if isinstance(c, bytes) else c for c in county]
    )
    # When another home enters county, Core fills omitted rows with UNKNOWN.
    # Preserve the usual first-county default for those homes only. An
    # explicit UNKNOWN still takes Denver's rates.
    if not np.isin(county, ["", "UNKNOWN"]).any():
        return county
    simulation = person.simulation
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    homes = situation.get("households", {})
    household = simulation.populations["household"]
    if (
        homes
        and household.count % len(homes) == 0
        and has_input_for_period(simulation, "county", year)
    ):
        omitted = []
        for home in homes.values():
            entry = home.get("county", {})
            omitted.append(
                isinstance(entry, dict)
                and year.start.year not in entry
                and str(year) not in entry
            )
        blank = household.project(np.tile(omitted, household.count // len(homes)))
        if has_input_for_period(simulation, "county_str", year):
            blank &= person.household("county_str", year) == ""
        county = where(
            blank
            & np.isin(county, ["", "UNKNOWN"])
            & (person.household("county_fips", year) == ""),
            "ADAMS_COUNTY_CO",
            county,
        )
    return county


def reports_adams(person, year):
    # A calculated county or county_str can name Adams solely because
    # it comes first in Colorado. Check the input arrays row by row.
    household = person.household
    simulation = person.simulation
    reported = household("county_fips", year) == "08001"
    if has_input_for_period(simulation, "county", year):
        reported |= household("county", year).decode_to_str() == "ADAMS_COUNTY_CO"
    if has_input_for_period(simulation, "county_str", year):
        name = household("county_str", year)
        reported |= (name == "ADAMS_COUNTY_CO") | (name == b"ADAMS_COUNTY_CO")
    return reported


class co_ccap_full_time_daily_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program full-time daily rate for the child's provider"
    defined_for = StateCode.CO
    reference = (
        # 8 CCR 1403-1 3.130, PDF pages 118 and 119: state-established
        # licensed rates by age band, provider type and quality level, and
        # county rates for qualified exempt providers.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=118",
        "https://drive.google.com/file/d/1wK5dCjkW_uqj06tTd0af9-fC6gAfGu5v/view",
        "https://drive.google.com/drive/folders/1YSLL5Sn32NyKbp8Z0063ldFbAhQwfHW_",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.ccap.rates
        # Keep the household county default. Unknown names, including ones
        # ending in _CO, take Denver rates across all three provider tables.
        county = rate_county(person, period)
        counties = list(p.licensed_center.SCHOOL_AGE.TIER_1_2)
        county = np.where(np.isin(county, counties), county, "DENVER_COUNTY_CO")
        tier = person("co_ccap_quality_tier", period)
        center = p.licensed_center[person("co_ccap_center_age_band", period)][tier][
            county
        ]
        home = p.licensed_home[person("co_ccap_home_age_band", period)][tier][county]
        qualified_exempt = p.qualified_exempt[
            person("co_ccap_qualified_exempt_age_band", period)
        ][county]
        provider_type = person("co_ccap_provider_type", period)
        return select(
            [
                provider_type == COCCAPProviderType.LICENSED_CENTER,
                provider_type == COCCAPProviderType.LICENSED_HOME,
            ],
            [center, home],
            default=qualified_exempt,
        )
