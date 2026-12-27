from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_provider_type import (
    COCCAPProviderType,
)
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)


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
        county = household_county_str(person.household, period.this_year)
        # A county outside Colorado, or UNKNOWN, reads Denver's rates, as
        # co_ccap_fpg_eligible does. A household that reports neither a
        # county nor a county FIPS code gets Adams County, which county's
        # formula assigns as Colorado's first county, unless another
        # household in the simulation supplies `county`; then it gets
        # UNKNOWN, and so Denver's rates. The tables list Colorado's 64
        # counties only, so any other county would fail the lookup; the state
        # suffix in each county's name picks out the ones they hold.
        in_colorado = county_has_state_suffix(county, "CO")
        county = np.where(in_colorado, county, "DENVER_COUNTY_CO")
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
